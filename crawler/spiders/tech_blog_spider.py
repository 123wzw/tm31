import json
import re
from datetime import datetime
from urllib.parse import urljoin, urlparse
import scrapy
from scrapy_redis.spiders import RedisSpider
from crawler.items import ArticleItem


class TechBlogSpider(RedisSpider):
    name = 'tech_blog'
    redis_key = 'tech_blog:start_urls'

    def __init__(self, *args, **kwargs):
        super(TechBlogSpider, self).__init__(*args, **kwargs)
        self.allowed_domains = kwargs.get('allowed_domains', '').split(',') if kwargs.get('allowed_domains') else []
        self.incremental = kwargs.get('incremental', 'true').lower() == 'true'
        self.last_crawl_time = None

    def parse(self, response):
        if not self.allowed_domains:
            parsed = urlparse(response.url)
            self.allowed_domains = [parsed.netloc]

        article_urls = self._extract_article_urls(response)
        for url in article_urls:
            yield scrapy.Request(url, callback=self.parse_article)

        next_page = self._extract_next_page(response)
        if next_page:
            yield scrapy.Request(next_page, callback=self.parse)

    def parse_article(self, response):
        item = ArticleItem()
        item['url'] = response.url
        item['title'] = self._extract_title(response)
        item['author'] = self._extract_author(response)
        item['tags'] = self._extract_tags(response)
        item['publish_time'] = self._extract_publish_time(response)
        item['content'] = self._extract_content(response)
        item['external_links'] = self._extract_external_links(response)
        
        if self.incremental and self._should_skip_article(item, response):
            self.logger.info(f"Skipping unchanged article: {item['title']}")
            return
        
        yield item

    def _extract_article_urls(self, response):
        patterns = [
            response.css('a::attr(href)').getall(),
            response.xpath('//a/@href').getall(),
        ]
        
        urls = set()
        for pattern_list in patterns:
            for url in pattern_list:
                full_url = urljoin(response.url, url)
                if self._is_article_url(full_url):
                    urls.add(full_url)
        
        return list(urls)

    def _is_article_url(self, url):
        parsed = urlparse(url)
        if parsed.netloc not in self.allowed_domains:
            return False
        
        path = parsed.path
        article_patterns = [
            r'/\d{4}/\d{2}/\d{2}/',
            r'/article/\d+',
            r'/posts?/',
            r'/blog/\d+',
            r'/\d+\.html?$',
        ]
        
        return any(re.search(pattern, path) for pattern in article_patterns)

    def _extract_next_page(self, response):
        next_selectors = [
            'a.next::attr(href)',
            'a[rel="next"]::attr(href)',
            '.next-page a::attr(href)',
            '.pagination .next a::attr(href)',
        ]
        
        for selector in next_selectors:
            next_url = response.css(selector).get()
            if next_url:
                return urljoin(response.url, next_url)
        
        return None

    def _extract_title(self, response):
        title_selectors = [
            'h1::text',
            '.article-title::text',
            '.post-title::text',
            '.entry-title::text',
            'title::text',
        ]
        
        for selector in title_selectors:
            title = response.css(selector).get()
            if title:
                return title.strip()
        
        return ''

    def _extract_author(self, response):
        author_selectors = [
            '.author::text',
            '.post-author::text',
            '.entry-author::text',
            'meta[name="author"]::attr(content)',
        ]
        
        for selector in author_selectors:
            author = response.css(selector).get()
            if author:
                return author.strip()
        
        return ''

    def _extract_tags(self, response):
        tags = []
        
        tag_selectors = [
            '.tags a::text',
            '.post-tags a::text',
            '.entry-tags a::text',
            '.tag-links a::text',
        ]
        
        for selector in tag_selectors:
            found_tags = response.css(selector).getall()
            if found_tags:
                tags.extend([t.strip() for t in found_tags if t.strip()])
        
        return list(set(tags))

    def _extract_publish_time(self, response):
        time_selectors = [
            '.publish-time::text',
            '.post-date::text',
            '.entry-date::text',
            'meta[property="article:published_time"]::attr(content)',
            'time::attr(datetime)',
        ]
        
        for selector in time_selectors:
            pub_time = response.css(selector).get()
            if pub_time:
                return pub_time.strip()
        
        return ''

    def _extract_content(self, response):
        content_selectors = [
            '.article-content',
            '.post-content',
            '.entry-content',
            '.post-body',
            'article',
        ]
        
        for selector in content_selectors:
            content = response.css(selector).get()
            if content:
                return self._clean_html(content)
        
        return ''

    def _clean_html(self, html):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, 'html.parser')
        
        for script in soup(['script', 'style', 'nav', 'footer', 'header']):
            script.decompose()
        
        text = soup.get_text(separator='\n', strip=True)
        return re.sub(r'\n+', '\n', text).strip()

    def _extract_external_links(self, response):
        links = []
        parsed_base = urlparse(response.url)
        
        for link in response.css('a::attr(href)').getall():
            full_link = urljoin(response.url, link)
            parsed_link = urlparse(full_link)
            if parsed_link.netloc and parsed_link.netloc != parsed_base.netloc:
                links.append(full_link)
        
        return list(set(links))

    def _should_skip_article(self, item, response):
        if not self.last_crawl_time:
            return False
        
        pub_time_str = item.get('publish_time', '')
        if pub_time_str:
            try:
                pub_time = self._parse_time(pub_time_str)
                if pub_time and pub_time <= self.last_crawl_time:
                    return True
            except:
                pass
        
        return False

    def _parse_time(self, time_str):
        formats = [
            '%Y-%m-%d %H:%M:%S',
            '%Y-%m-%d',
            '%Y/%m/%d',
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(time_str, fmt)
            except ValueError:
                continue
        
        return None
