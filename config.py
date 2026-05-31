from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    redis_url: str = "redis://localhost:6379"
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0

    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_db: str = "knowledge_graph"
    mongodb_collection: str = "articles"

    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "neo4j123456"

    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/1"

    bloom_filter_key: str = "bloom:dupefilter:auto"
    bloom_filter_capacity: int = 100000
    bloom_filter_error_rate: float = 0.01
    bloom_filter_chunk_size: int = 4096
    bloom_use_redisbloom: bool = True

    spacy_model: str = "zh_core_web_sm"

    elasticsearch_url: str = "http://localhost:9200"
    elasticsearch_audit_index: str = "kg_audit"

    class Config:
        env_file = ".env"


@lru_cache()
def get_settings():
    return Settings()
