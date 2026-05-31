from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime


class CrawlTaskRequest(BaseModel):
    start_urls: List[str]
    allowed_domains: Optional[List[str]] = None
    incremental: bool = True
    max_pages: Optional[int] = None


class CrawlTaskResponse(BaseModel):
    task_id: str
    status: str
    start_urls: List[str]
    created_at: datetime


class CypherQueryRequest(BaseModel):
    query: str
    params: Optional[Dict[str, Any]] = None


class GraphDataResponse(BaseModel):
    nodes: List[Dict[str, Any]]
    links: List[Dict[str, Any]]


class StatisticsResponse(BaseModel):
    node_count: int
    edge_count: int
    node_types: List[Dict[str, Any]]
    relation_types: List[Dict[str, Any]]


class ArticleResponse(BaseModel):
    article_id: str
    url: str
    title: str
    author: Optional[str] = None
    tags: List[str] = []
    publish_time: Optional[str] = None
    content: Optional[str] = None
    external_links: List[str] = []
    crawled_at: datetime
    updated_at: datetime


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    result: Optional[Dict[str, Any]] = None
    date_done: Optional[datetime] = None


class KGUpdateRequest(BaseModel):
    article_ids: Optional[List[str]] = None
    limit: Optional[int] = 100


class NodeSearchRequest(BaseModel):
    keyword: str
    limit: int = 50


class NodeNeighborsRequest(BaseModel):
    node_name: str
    depth: int = 1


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

class AuditLogResponse(BaseModel):
    logs: List[Dict[str, Any]]
    total: int
