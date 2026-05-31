import sys
import os
import redis
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings


def run_spider(start_urls, allowed_domains=None, incremental=True):
    settings = get_project_settings()
    r = redis.Redis.from_url(settings.get('REDIS_URL'))
    
    redis_key = 'tech_blog:start_urls'
    
    for url in start_urls:
        r.lpush(redis_key, url)
    
    process = CrawlerProcess(settings)
    
    spider_kwargs = {}
    if allowed_domains:
        spider_kwargs['allowed_domains'] = ','.join(allowed_domains)
    spider_kwargs['incremental'] = str(incremental).lower()
    
    process.crawl('tech_blog', **spider_kwargs)
    process.start()


def push_urls_to_redis(urls, redis_key='tech_blog:start_urls'):
    settings = get_project_settings()
    r = redis.Redis.from_url(settings.get('REDIS_URL'))
    for url in urls:
        r.lpush(redis_key, url)
    print(f"Pushed {len(urls)} URLs to Redis")


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python run_spider.py <start_url> [allowed_domain1,allowed_domain2,...]")
        sys.exit(1)
    
    start_url = sys.argv[1]
    allowed_domains = sys.argv[2].split(',') if len(sys.argv) > 2 else None
    
    run_spider([start_url], allowed_domains)
