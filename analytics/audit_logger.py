from datetime import datetime
from typing import Optional, Dict, List
import json


class AuditLogger:
    def __init__(self, es_host: str = 'http://localhost:9200', index_prefix: str = 'kg_audit'):
        self.es_host = es_host
        self.index_prefix = index_prefix
        self._client = None

    def _get_client(self):
        if self._client is None:
            try:
                from elasticsearch import Elasticsearch
                self._client = Elasticsearch([self.es_host])
            except ImportError:
                print("[AuditLogger] elasticsearch 库未安装，审计日志将输出到控制台")
                self._client = None
        return self._client

    def _get_index_name(self):
        return f"{self.index_prefix}-{datetime.utcnow().strftime('%Y.%m')}"

    def log(self, action: str, target_type: str, target_name: str, 
            details: Optional[Dict] = None, user: str = 'system', 
            before: Optional[Dict] = None, after: Optional[Dict] = None):
        entry = {
            'timestamp': datetime.utcnow().isoformat(),
            'action': action,
            'target_type': target_type,
            'target_name': target_name,
            'user': user,
            'details': details or {},
            'before_state': before,
            'after_state': after
        }
        
        client = self._get_client()
        if client:
            try:
                client.index(index=self._get_index_name(), body=entry)
            except Exception as e:
                print(f"[AuditLogger] ES写入失败: {e}, 日志内容: {json.dumps(entry, ensure_ascii=False)}")
        else:
            print(f"[AuditLogger] {json.dumps(entry, ensure_ascii=False)}")
        
        return entry

    def log_node_add(self, node_name: str, node_type: str, properties: Optional[Dict] = None, user: str = 'system'):
        return self.log(
            action='ADD_NODE',
            target_type='node',
            target_name=node_name,
            details={'node_type': node_type, 'properties': properties},
            after_state={'name': node_name, 'type': node_type, **(properties or {})}
        )

    def log_node_delete(self, node_name: str, node_properties: Optional[Dict] = None, user: str = 'system'):
        return self.log(
            action='DELETE_NODE',
            target_type='node',
            target_name=node_name,
            before_state=node_properties
        )

    def log_node_update(self, node_name: str, before: Dict, after: Dict, user: str = 'system'):
        return self.log(
            action='UPDATE_NODE',
            target_type='node',
            target_name=node_name,
            before_state=before,
            after_state=after
        )

    def log_edge_add(self, source: str, target: str, relation: str, user: str = 'system'):
        return self.log(
            action='ADD_EDGE',
            target_type='edge',
            target_name=f"{source}->{target}",
            details={'source': source, 'target': target, 'relation': relation},
            after_state={'source': source, 'target': target, 'relation': relation}
        )

    def log_edge_delete(self, source: str, target: str, relation: str, user: str = 'system'):
        return self.log(
            action='DELETE_EDGE',
            target_type='edge',
            target_name=f"{source}->{target}",
            before_state={'source': source, 'target': target, 'relation': relation}
        )

    def query_logs(self, action: Optional[str] = None, target_type: Optional[str] = None,
                   target_name: Optional[str] = None, user: Optional[str] = None,
                   start_time: Optional[str] = None, end_time: Optional[str] = None,
                   size: int = 50) -> List[Dict]:
        client = self._get_client()
        if not client:
            return []

        must = []
        if action:
            must.append({'term': {'action': action}})
        if target_type:
            must.append({'term': {'target_type': target_type}})
        if target_name:
            must.append({'match': {'target_name': target_name}})
        if user:
            must.append({'term': {'user': user}})
        if start_time or end_time:
            range_filter = {'range': {'timestamp': {}}}
            if start_time:
                range_filter['range']['timestamp']['gte'] = start_time
            if end_time:
                range_filter['range']['timestamp']['lte'] = end_time
            must.append(range_filter)

        query = {'bool': {'must': must}} if must else {'match_all': {}}

        try:
            result = client.search(
                index=f"{self.index_prefix}-*",
                body={
                    'query': query,
                    'sort': [{'timestamp': {'order': 'desc'}}],
                    'size': size
                }
            )
            return [hit['_source'] for hit in result.get('hits', {}).get('hits', [])]
        except Exception as e:
            print(f"[AuditLogger] 查询失败: {e}")
            return []

    def ensure_index(self):
        client = self._get_client()
        if not client:
            return
        
        index_name = self._get_index_name()
        mapping = {
            "mappings": {
                "properties": {
                    "timestamp": {"type": "date"},
                    "action": {"type": "keyword"},
                    "target_type": {"type": "keyword"},
                    "target_name": {"type": "text", "fields": {"keyword": {"type": "keyword"}}},
                    "user": {"type": "keyword"},
                    "details": {"type": "object", "enabled": True},
                    "before_state": {"type": "object", "enabled": True},
                    "after_state": {"type": "object", "enabled": True}
                }
            }
        }
        try:
            if not client.indices.exists(index=index_name):
                client.indices.create(index=index_name, body=mapping)
        except Exception as e:
            print(f"[AuditLogger] 索引创建失败: {e}")
