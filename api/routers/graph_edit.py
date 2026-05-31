from fastapi import APIRouter, Depends, HTTPException, Body
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from api.dependencies import get_neo4j_store
from knowledge_graph.neo4j_store import Neo4jStore
from config import get_settings, Settings
from analytics.audit_logger import AuditLogger


class AddNodeRequest(BaseModel):
    name: str
    label: str
    properties: Optional[Dict[str, Any]] = None

class UpdateNodeRequest(BaseModel):
    properties: Dict[str, Any]

class AddEdgeRequest(BaseModel):
    source_name: str
    target_name: str
    relation: str
    properties: Optional[Dict[str, Any]] = None

class DeleteEdgeRequest(BaseModel):
    source_name: str
    target_name: str
    relation: Optional[str] = None


router = APIRouter(prefix="/graph/edit", tags=["graph-edit"])


def _get_audit_logger():
    settings = get_settings()
    logger = AuditLogger(es_host=settings.elasticsearch_url, index_prefix='kg_audit')
    logger.ensure_index()
    return logger


@router.post("/nodes")
async def add_node(
    request: AddNodeRequest,
    store: Neo4jStore = Depends(get_neo4j_store)
):
    audit = _get_audit_logger()
    try:
        store.execute_cypher(
            f"MERGE (n:{request.label} {{name: $name}}) SET n += $props",
            {'name': request.name, 'props': request.properties or {}}
        )
        audit.log_node_add(request.name, request.label, request.properties)
        return {"message": "Node added", "name": request.name, "label": request.label}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/nodes/{node_name}")
async def update_node(
    node_name: str,
    request: UpdateNodeRequest,
    store: Neo4jStore = Depends(get_neo4j_store)
):
    audit = _get_audit_logger()
    try:
        before = store.execute_cypher(
            "MATCH (n {name: $name}) RETURN n",
            {'name': node_name}
        )
        if not before:
            raise HTTPException(status_code=404, detail="Node not found")
        
        before_data = dict(before[0].get('n', {}))
        
        store.execute_cypher(
            "MATCH (n {name: $name}) SET n += $props",
            {'name': node_name, 'props': request.properties}
        )
        
        audit.log_node_update(node_name, before_data, request.properties)
        return {"message": "Node updated", "name": node_name}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/nodes/{node_name}")
async def delete_node(
    node_name: str,
    store: Neo4jStore = Depends(get_neo4j_store)
):
    audit = _get_audit_logger()
    try:
        before = store.execute_cypher(
            "MATCH (n {name: $name}) RETURN n",
            {'name': node_name}
        )
        if not before:
            raise HTTPException(status_code=404, detail="Node not found")
        
        before_data = dict(before[0].get('n', {}))
        
        store.execute_cypher(
            "MATCH (n {name: $name}) DETACH DELETE n",
            {'name': node_name}
        )
        
        audit.log_node_delete(node_name, before_data)
        return {"message": "Node deleted", "name": node_name}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/edges")
async def add_edge(
    request: AddEdgeRequest,
    store: Neo4jStore = Depends(get_neo4j_store)
):
    audit = _get_audit_logger()
    try:
        relation_type = request.relation.upper().replace(' ', '_').replace('-', '_')
        store.execute_cypher(
            f"""
            MATCH (a {{name: $source_name}})
            MATCH (b {{name: $target_name}})
            MERGE (a)-[r:{relation_type}]->(b)
            SET r += $props
            """,
            {
                'source_name': request.source_name,
                'target_name': request.target_name,
                'props': request.properties or {'relation': request.relation}
            }
        )
        audit.log_edge_add(request.source_name, request.target_name, request.relation)
        return {"message": "Edge added", "source": request.source_name, "target": request.target_name, "relation": request.relation}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/edges")
async def delete_edge(
    request: DeleteEdgeRequest,
    store: Neo4jStore = Depends(get_neo4j_store)
):
    audit = _get_audit_logger()
    try:
        if request.relation:
            relation_type = request.relation.upper().replace(' ', '_').replace('-', '_')
            store.execute_cypher(
                f"""
                MATCH (a {{name: $source_name}})-[r:{relation_type}]->(b {{name: $target_name}})
                DELETE r
                """,
                {'source_name': request.source_name, 'target_name': request.target_name}
            )
        else:
            store.execute_cypher(
                """
                MATCH (a {name: $source_name})-[r]->(b {name: $target_name})
                DELETE r
                """,
                {'source_name': request.source_name, 'target_name': request.target_name}
            )
        audit.log_edge_delete(request.source_name, request.target_name, request.relation or 'ANY')
        return {"message": "Edge deleted", "source": request.source_name, "target": request.target_name}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/audit-logs")
async def get_audit_logs(
    action: Optional[str] = None,
    target_type: Optional[str] = None,
    target_name: Optional[str] = None,
    size: int = 50
):
    audit = _get_audit_logger()
    logs = audit.query_logs(action=action, target_type=target_type, target_name=target_name, size=size)
    return {"logs": logs, "total": len(logs)}
