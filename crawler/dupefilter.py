import hashlib
import redis
from scrapy.dupefilters import BaseDupeFilter
from scrapy.utils.request import request_fingerprint


class RedisBloomDupeFilter(BaseDupeFilter):
    """基于 RedisBloom 模块的布隆过滤器去重器（推荐，更高效）"""
    
    def __init__(self, server, key, capacity=100000, error_rate=0.01):
        self.server = server
        self.key = key
        self.capacity = capacity
        self.error_rate = error_rate
        self._ensure_bloom_filter()

    def _ensure_bloom_filter(self):
        try:
            if not self.server.exists(self.key):
                self.server.execute_command(
                    'BF.RESERVE', 
                    self.key, 
                    self.error_rate, 
                    self.capacity,
                    'EXPANSION', 2
                )
        except redis.exceptions.ResponseError as e:
            if 'already exists' not in str(e).lower():
                raise

    @classmethod
    def from_settings(cls, settings):
        server = redis.Redis.from_url(settings.get('REDIS_URL'))
        key = settings.get('BLOOM_FILTER_KEY', 'bloom:dupefilter')
        capacity = settings.getint('BLOOM_FILTER_CAPACITY', 100000)
        error_rate = settings.getfloat('BLOOM_FILTER_ERROR_RATE', 0.01)
        return cls(server, key, capacity, error_rate)

    @classmethod
    def from_crawler(cls, crawler):
        return cls.from_settings(crawler.settings)

    def request_seen(self, request):
        fp = request_fingerprint(request)
        try:
            result = self.server.execute_command('BF.ADD', self.key, fp)
            return result == 0
        except redis.exceptions.ResponseError:
            return False

    def close(self, reason=''):
        pass

    def log(self, request, spider):
        pass


class BitMapBloomDupeFilter(BaseDupeFilter):
    """传统 Bitmap 布隆过滤器（内存优化版）"""
    
    def __init__(self, server, key, capacity=100000, error_rate=0.01, chunk_size=4096):
        self.server = server
        self.key = key
        self.capacity = capacity
        self.error_rate = error_rate
        self.chunk_size = chunk_size
        self.bit_size = self._get_bit_size(capacity, error_rate)
        self.hash_count = self._get_hash_count(self.bit_size, capacity)
        self.seeds = [i * 0x9E3779B1 for i in range(self.hash_count)]
        self.chunk_keys = {}

    def _get_chunk_key(self, pos):
        chunk_idx = pos // (self.chunk_size * 8)
        if chunk_idx not in self.chunk_keys:
            self.chunk_keys[chunk_idx] = f"{self.key}:{chunk_idx}"
        return self.chunk_keys[chunk_idx], pos % (self.chunk_size * 8)

    @classmethod
    def from_settings(cls, settings):
        server = redis.Redis.from_url(settings.get('REDIS_URL'))
        key = settings.get('BLOOM_FILTER_KEY', 'bloom:dupefilter')
        capacity = settings.getint('BLOOM_FILTER_CAPACITY', 100000)
        error_rate = settings.getfloat('BLOOM_FILTER_ERROR_RATE', 0.01)
        chunk_size = settings.getint('BLOOM_FILTER_CHUNK_SIZE', 4096)
        return cls(server, key, capacity, error_rate, chunk_size)

    @classmethod
    def from_crawler(cls, crawler):
        return cls.from_settings(crawler.settings)

    def _get_bit_size(self, n, p):
        import math
        m = -(n * math.log(p)) / (math.log(2) ** 2)
        return int(m)

    def _get_hash_count(self, m, n):
        import math
        k = (m / n) * math.log(2)
        return max(1, int(k))

    def _get_positions(self, fp):
        positions = []
        for seed in self.seeds:
            h = hashlib.md5((fp + str(seed)).encode()).hexdigest()
            pos = int(h, 16) % self.bit_size
            positions.append(pos)
        return positions

    def request_seen(self, request):
        fp = request_fingerprint(request)
        positions = self._get_positions(fp)
        
        chunk_ops = {}
        for pos in positions:
            chunk_key, chunk_pos = self._get_chunk_key(pos)
            if chunk_key not in chunk_ops:
                chunk_ops[chunk_key] = []
            chunk_ops[chunk_key].append(chunk_pos)
        
        pipe = self.server.pipeline()
        for chunk_key, poses in chunk_ops.items():
            for pos in poses:
                pipe.getbit(chunk_key, pos)
        results = pipe.execute()
        
        if all(results):
            return True
        
        pipe = self.server.pipeline()
        for chunk_key, poses in chunk_ops.items():
            for pos in poses:
                pipe.setbit(chunk_key, pos, 1)
        pipe.execute()
        
        return False

    def close(self, reason=''):
        pass

    def log(self, request, spider):
        pass


BloomDupeFilter = RedisBloomDupeFilter


def get_dupefilter_class(use_redisbloom=True):
    return RedisBloomDupeFilter if use_redisbloom else BitMapBloomDupeFilter
