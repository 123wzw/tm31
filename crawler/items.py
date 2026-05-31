import scrapy


class ArticleItem(scrapy.Item):
    url = scrapy.Field()
    title = scrapy.Field()
    author = scrapy.Field()
    tags = scrapy.Field()
    publish_time = scrapy.Field()
    content = scrapy.Field()
    external_links = scrapy.Field()
    crawled_at = scrapy.Field()
    updated_at = scrapy.Field()
    article_id = scrapy.Field()
