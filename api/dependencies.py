from fastapi import Depends
from pymongo import MongoClient
from neo4j import GraphDatabase
from config import get_settings, Settings


def get_mongodb_client(settings: Settings = Depends(get_settings)):
    client = MongoClient(settings.mongodb_url)
    try:
        yield client
    finally:
        client.close()


def get_mongodb_database(client: MongoClient = Depends(get_mongodb_client), settings: Settings = Depends(get_settings)):
    return client[settings.mongodb_db]


def get_neo4j_store(settings: Settings = Depends(get_settings)):
    from knowledge_graph.neo4j_store import Neo4jStore
    store = Neo4jStore(settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password)
    try:
        yield store
    finally:
        store.close()


def get_entity_extractor(settings: Settings = Depends(get_settings)):
    from knowledge_graph.entity_extractor import EntityExtractor
    return EntityExtractor(settings.spacy_model)
