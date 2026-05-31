from datetime import datetime
import hashlib
import pymongo
from itemadapter import ItemAdapter


class MongoDBPipeline:
    def __init__(self, mongodb_uri, mongodb_db, mongodb_collection):
        self.mongodb_uri = mongodb_uri
        self.mongodb_db = mongodb_db
        self.mongodb_collection = mongodb_collection

    @classmethod
    def from_crawler(cls, crawler):
        return cls(
            mongodb_uri=crawler.settings.get('MONGODB_URI'),
            mongodb_db=crawler.settings.get('MONGODB_DATABASE'),
            mongodb_collection=crawler.settings.get('MONGODB_COLLECTION')
        )

    def open_spider(self, spider):
        self.client = pymongo.MongoClient(self.mongodb_uri)
        self.db = self.client[self.mongodb_db]
        self.collection = self.db[self.mongodb_collection]
        self.collection.create_index('article_id', unique=True)
        self.collection.create_index('url', unique=True)
        self.collection.create_index('updated_at')

    def close_spider(self, spider):
        self.client.close()

    def process_item(self, item, spider):
        adapter = ItemAdapter(item)
        
        if not adapter.get('article_id'):
            adapter['article_id'] = hashlib.md5(adapter['url'].encode()).hexdigest()
        
        adapter['crawled_at'] = datetime.utcnow()
        adapter['updated_at'] = datetime.utcnow()
        
        existing = self.collection.find_one({'article_id': adapter['article_id']})
        
        if existing:
            if self._is_content_updated(existing, adapter.asdict()):
                self.collection.update_one(
                    {'article_id': adapter['article_id']},
                    {'$set': {
                        'title': adapter.get('title'),
                        'content': adapter.get('content'),
                        'tags': adapter.get('tags'),
                        'external_links': adapter.get('external_links'),
                        'updated_at': adapter['updated_at'],
                        'is_updated': True
                    }}
                )
                spider.logger.info(f"Updated article: {adapter.get('title')}")
            else:
                spider.logger.debug(f"Article unchanged: {adapter.get('title')}")
        else:
            self.collection.insert_one(adapter.asdict())
            spider.logger.info(f"Inserted new article: {adapter.get('title')}")
        
        return item

    def _is_content_updated(self, old_data, new_data):
        old_hash = hashlib.md5((old_data.get('title', '') + old_data.get('content', '')).encode()).hexdigest()
        new_hash = hashlib.md5((new_data.get('title', '') + new_data.get('content', '')).encode()).hexdigest()
        return old_hash != new_hash
