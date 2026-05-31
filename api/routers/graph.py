from fastapi import APIRouter, Depends, HTTPException
from typing import List, Dict, Any
from api.models import (
    CypherQueryRequest,
    GraphDataResponse,
    StatisticsResponse,
    KGUpdateRequest,
    NodeSearchRequest,
    NodeNeighborsRequest
)
from api.dependencies import get_neo4j_store, get_entity_extractor, get_mongodb_database
from knowledge_graph.neo4j_store import Neo4jStore
from knowledge_graph.entity_extractor import EntityExtractor
from pymongo.database import Database


router = APIRouter(prefix="/graph", tags=["graph"])


@router.post("/query")
async def execute_cypher_query(
    request: CypherQueryRequest,
    store: Neo4jStore = Depends(get_neo4j_store)
):
    try:
        results = store.execute_cypher(request.query, request.params)
        return {"results": results}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/data", response_model=GraphDataResponse)
async def get_graph_data(
    limit: int = 1000,
    store: Neo4jStore = Depends(get_neo4j_store)
):
    return store.get_graph_data(limit=limit)


@router.get("/statistics", response_model=StatisticsResponse)
async def get_graph_statistics(store: Neo4jStore = Depends(get_neo4j_store)):
    return store.get_statistics()


@router.get("/export/d3")
async def export_d3_json(
    limit: int = 1000,
    store: Neo4jStore = Depends(get_neo4j_store)
):
    return store.get_graph_data(limit=limit)


@router.post("/update")
async def update_knowledge_graph(
    request: KGUpdateRequest,
    store: Neo4jStore = Depends(get_neo4j_store),
    extractor: EntityExtractor = Depends(get_entity_extractor),
    db: Database = Depends(get_mongodb_database)
):
    query = {}
    if request.article_ids:
        query["article_id"] = {"$in": request.article_ids}
    
    articles = list(db.articles.find(query).limit(request.limit or 100))
    
    if not articles:
        raise HTTPException(status_code=404, detail="No articles found")
    
    nodes_count, edges_count = store.import_articles(articles, extractor)
    
    return {
        "message": "Knowledge graph updated successfully",
        "articles_processed": len(articles),
        "nodes_added": nodes_count,
        "edges_added": edges_count
    }


@router.get("/search")
async def search_nodes(
    keyword: str,
    limit: int = 50,
    store: Neo4jStore = Depends(get_neo4j_store)
):
    nodes = store.search_nodes(keyword, limit=limit)
    return {"nodes": nodes}


@router.get("/neighbors")
async def get_node_neighbors(
    node_name: str,
    depth: int = 1,
    store: Neo4jStore = Depends(get_neo4j_store)
):
    return store.get_node_neighbors(node_name, depth=depth)


@router.delete("/clear")
async def clear_knowledge_graph(store: Neo4jStore = Depends(get_neo4j_store)):
    store.clear_database()
    return {"message": "Knowledge graph cleared successfully"}


@router.post("/indexes")
async def create_indexes(store: Neo4jStore = Depends(get_neo4j_store)):
    store.create_indexes()
    return {"message": "Indexes created successfully"}
