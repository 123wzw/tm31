import redis
from scrapy.dupefilters import BaseDupeFilter
from crawler.dupefilter import RedisBloomDupeFilter, BitMapBloomDupeFilter


class AutoDupeFilter(BaseDupeFilter):
    """自动适配的布隆过滤器去重器
    - 优先使用 RedisBloom 模块（如果可用）
    - 不可用时自动降级到分段 Bitmap 模式
    """

    def __init__(self, server, key, capacity=100000, error_rate=0.01, chunk_size=4096):
        self.server = server
        self.key = key
        self.capacity = capacity
        self.error_rate = error_rate
        self.chunk_size = chunk_size
        self._inner_filter = None
        self._init_filter()

    def _init_filter(self):
        try:
            self.server.ping()
            self.server.execute_command('BF.INFO', 'non_existent_key')
            self._inner_filter = RedisBloomDupeFilter(
                self.server, self.key, self.capacity, self.error_rate
            )
            print("[DupeFilter] 使用 RedisBloom 模块")
        except redis.exceptions.ResponseError as e:
            if 'unknown command' in str(e).lower() or 'not found' in str(e).lower():
                self._inner_filter = BitMapBloomDupeFilter(
                    self.server, self.key, self.capacity, self.error_rate, self.chunk_size
                )
                print(f"[DupeFilter] RedisBloom 不可用，降级到 Bitmap 模式 (容量: {self.capacity}, 误判率: {self.error_rate})")
            else:
                raise
        except Exception as e:
            self._inner_filter = BitMapBloomDupeFilter(
                self.server, self.key, self.capacity, self.error_rate, self.chunk_size
            )
            print(f"[DupeFilter] 连接异常，使用 Bitmap 模式: {e}")

    @classmethod
    def from_settings(cls, settings):
        server = redis.Redis.from_url(settings.get('REDIS_URL'))
        key = settings.get('BLOOM_FILTER_KEY', 'bloom:dupefilter:auto')
        capacity = settings.getint('BLOOM_FILTER_CAPACITY', 100000)
        error_rate = settings.getfloat('BLOOM_FILTER_ERROR_RATE', 0.01)
        chunk_size = settings.getint('BLOOM_FILTER_CHUNK_SIZE', 4096)
        return cls(server, key, capacity, error_rate, chunk_size)

    @classmethod
    def from_crawler(cls, crawler):
        return cls.from_settings(crawler.settings)

    def request_seen(self, request):
        return self._inner_filter.request_seen(request)

    def close(self, reason=''):
        if self._inner_filter:
            self._inner_filter.close(reason)

    def log(self, request, spider):
        if self._inner_filter:
            self._inner_filter.log(request, spider)
