import os
import sys
from celery import Celery
from datetime import datetime
import redis
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import get_settings

settings = get_settings()

celery = Celery(
    'crawler_tasks',
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend
)

celery.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='Asia/Shanghai',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,
    task_soft_time_limit=3300,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=100,
)


@celery.task(bind=True)
def crawl_website(self, start_urls, allowed_domains=None, incremental=True):
    from twisted.internet import reactor
    from scrapy.crawler import CrawlerRunner
    from scrapy.utils.log import configure_logging

    self.update_state(state='PROGRESS', meta={'status': 'Initializing crawler...'})

    os.environ.setdefault('SCRAPY_SETTINGS_MODULE', 'crawler.settings')
    scrapy_settings = get_project_settings()

    r = redis.Redis.from_url(settings.redis_url)
    redis_key = 'tech_blog:start_urls'

    for url in start_urls:
        r.lpush(redis_key, url)

    configure_logging()
    runner = CrawlerRunner(scrapy_settings)

    spider_kwargs = {}
    if allowed_domains:
        spider_kwargs['allowed_domains'] = ','.join(allowed_domains)
    spider_kwargs['incremental'] = str(incremental).lower()

    class CrawlerStats:
        def __init__(self):
            self.items_scraped = 0
            self.pages_crawled = 0

        def item_scraped(self, item, response, spider):
            self.items_scraped += 1

        def response_received(self, response, request, spider):
            self.pages_crawled += 1

    stats = CrawlerStats()

    from crawler.spiders.tech_blog_spider import TechBlogSpider

    deferred = runner.crawl(TechBlogSpider, **spider_kwargs)

    self.update_state(state='PROGRESS', meta={'status': 'Crawling started...'})

    try:
        reactor.run(installSignalHandlers=False)
    except Exception as e:
        pass

    return {
        'status': 'COMPLETED',
        'start_urls': start_urls,
        'allowed_domains': allowed_domains,
        'incremental': incremental,
        'completed_at': datetime.utcnow().isoformat()
    }


@celery.task
def build_knowledge_graph(article_ids=None, limit=100):
    from pymongo import MongoClient
    from knowledge_graph.entity_extractor import EntityExtractor
    from knowledge_graph.neo4j_store import Neo4jStore

    mongo_client = MongoClient(settings.mongodb_url)
    db = mongo_client[settings.mongodb_db]

    query = {}
    if article_ids:
        query['article_id'] = {'$in': article_ids}

    articles = list(db.articles.find(query).limit(limit))

    if not articles:
        return {'message': 'No articles found', 'articles_processed': 0}

    extractor = EntityExtractor(settings.spacy_model)
    neo4j_store = Neo4jStore(settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password)

    try:
        G = extractor.build_knowledge_graph(articles)
        neo4j_store.import_graph(G)

        return {
            'message': 'Knowledge graph built successfully',
            'articles_processed': len(articles),
            'nodes_added': G.number_of_nodes(),
            'edges_added': G.number_of_edges()
        }
    finally:
        mongo_client.close()
        neo4j_store.close()


@celery.task
def incremental_crawl_update():
    from pymongo import MongoClient

    mongo_client = MongoClient(settings.mongodb_url)
    db = mongo_client[settings.mongodb_db]

    last_crawl_time = redis.Redis.from_url(settings.redis_url).get('last_crawl_time')
    if last_crawl_time:
        last_crawl_time = last_crawl_time.decode('utf-8')

    r = redis.Redis.from_url(settings.redis_url)
    r.set('last_crawl_time', datetime.utcnow().isoformat())

    mongo_client.close()

    return {
        'message': 'Incremental crawl timestamp updated',
        'last_crawl_time': last_crawl_time
    }


@celery.on_after_configure.connect
def setup_periodic_tasks(sender, **kwargs):
    sender.add_periodic_task(
        3600.0,
        incremental_crawl_update.s(),
        name='Update crawl timestamp every hour'
    )


if __name__ == '__main__':
    celery.start()
