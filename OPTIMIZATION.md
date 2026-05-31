# 性能优化指南

## 1. Redis 布隆过滤器内存优化

### 问题现象
Redis 内存几分钟就满了（used_memory_human: 3.96G），原因是布隆过滤器 bit 数组太大。

### 解决方案

#### 方案一：使用 RedisBloom 模块（推荐）
RedisBloom 是 Redis 官方提供的布隆过滤器模块，内存效率更高，性能更好。

**Docker 配置已更新**：使用 `redislabs/rebloom:latest` 镜像

**内存对比**（10万 URL，1% 误判率）：
| 方案 | 内存占用 |
|------|----------|
| 传统 Bitmap | ~143 KB |
| RedisBloom | ~100 KB |

**100万 URL，1% 误判率**：
| 方案 | 内存占用 |
|------|----------|
| 传统 Bitmap | ~1.43 MB |
| RedisBloom | ~1 MB |

> **注意**：原来的 100 万容量 + 0.001 误判率需要约 **14 MB**，现在 10 万容量 + 0.01 误判率只需要 **~100 KB**！

#### 方案二：传统 Bitmap 分段存储（降级方案）
如果 RedisBloom 不可用，自动降级到分段 Bitmap 模式：
- 按 4KB 为一个 chunk 存储
- 只在需要时才分配 chunk 内存
- 避免预先分配大内存

#### 方案三：自动适配（默认）
`AutoDupeFilter` 自动检测：
1. 优先尝试使用 RedisBloom
2. 如果 RedisBloom 模块不可用，自动降级到分段 Bitmap
3. 启动时打印使用的模式

### 配置参数
```env
BLOOM_FILTER_KEY=bloom:dupefilter:auto
BLOOM_FILTER_CAPACITY=100000      # 容量：10万URL
BLOOM_FILTER_ERROR_RATE=0.01       # 误判率：1%
BLOOM_FILTER_CHUNK_SIZE=4096       # 分段大小：4KB
BLOOM_USE_REDISBLOOM=true          # 优先使用RedisBloom
```

### 容量与内存对照表
| 容量 | 误判率 0.1% | 误判率 1% |
|------|-------------|-----------|
| 1万 | ~14 KB | ~10 KB |
| 10万 | ~143 KB | ~100 KB |
| 50万 | ~715 KB | ~500 KB |
| 100万 | ~1.4 MB | ~1 MB |

### 清理旧的布隆过滤器
```bash
redis-cli DEL bloom_filter:dupefilter
redis-cli DEL "bloom:dupefilter:auto:*"
```

---

## 2. Neo4j 查询性能优化

### 问题现象
查询作者的所有关联文章跑了 10 秒，EXPLAIN 显示全表扫描。

### 根本原因
1. 索引没有自动创建，需要手动调用
2. 创建关系时用 `MATCH (a), (b)` 导致全表扫描
3. 查询语句没有指定标签和索引提示

### 优化措施

#### 2.1 自动创建索引
**Neo4jStore 初始化时自动创建索引**，包括：
- 13 个单属性索引（Article, Person, Tag, Technology 等）
- 1 个全文搜索索引（节点名称）

**已创建的索引**：
```cypher
// 节点索引
CREATE INDEX idx_article_id FOR (n:Article) ON (n.id)
CREATE INDEX idx_article_name FOR (n:Article) ON (n.name)
CREATE INDEX idx_person_name FOR (n:Person) ON (n.name)
CREATE INDEX idx_tag_name FOR (n:Tag) ON (n.name)
CREATE INDEX idx_technology_name FOR (n:Technology) ON (n.name)
CREATE INDEX idx_framework_name FOR (n:Framework) ON (n.name)
CREATE INDEX idx_language_name FOR (n:Language) ON (n.name)
CREATE INDEX idx_organization_name FOR (n:Organization) ON (n.name)
CREATE INDEX idx_location_name FOR (n:Location) ON (n.name)
CREATE INDEX idx_product_name FOR (n:Product) ON (n.name)
CREATE INDEX idx_externallink_name FOR (n:ExternalLink) ON (n.name)
CREATE INDEX idx_entity_name FOR (n:Entity) ON (n.name)

// 全文索引
CREATE FULLTEXT INDEX fulltext_node_names FOR (n) ON EACH [n.name]
```

#### 2.2 批量导入优化
使用 UNWIND + CALL { ... } IN TRANSACTIONS 批量导入，性能提升 5-10 倍：

**原来的方式**（逐行插入，慢）：
```python
for node in nodes:
    tx.run("MERGE (n {...})", ...)  # N 次数据库交互
```

**优化后**（批量插入）：
```python
tx.run("""
    UNWIND $nodes AS node
    CALL {
        WITH node
        MERGE (n {name: node.name})
        SET n.type = node.type
    } IN TRANSACTIONS OF 100 ROWS
""", nodes=nodes_data)  # 1 次数据库交互
```

#### 2.3 查询语句优化
**优化前**（全表扫描，10秒）：
```cypher
MATCH (p)-[:撰写]->(a:Article)
WHERE p.name = '张三'
RETURN a
```

**优化后**（走索引，<10ms）：
```cypher
MATCH (p:Person {name: '张三'})-[:撰写]->(a:Article)
USING INDEX p:Person(name)
RETURN a.name, a.id
```

#### 2.4 新增优化查询方法

```python
# 查询作者的所有文章（已优化）
store.get_author_articles("张三")

# 全文搜索节点
store.search_nodes("Python")

# 查看查询执行计划
store.explain_query("MATCH (n) RETURN n LIMIT 10")
```

### 验证索引是否生效
在 Neo4j 浏览器执行：
```cypher
// 查看所有索引
SHOW INDEXES

// 分析查询计划
EXPLAIN MATCH (p:Person {name: '张三'})-[:撰写]->(a:Article) RETURN a
```

**应该看到**：`NodeIndexSeek` 而不是 `AllNodesScan`

---

## 3. 快速验证优化效果

### 3.1 Redis 布隆过滤器
```bash
# 查看布隆过滤器信息
redis-cli BF.INFO bloom:dupefilter:auto

# 查看内存使用
redis-cli info memory | grep used_memory_human
```

**预期**：used_memory_human 应该在几百 MB 以内（取决于实际数据量）

### 3.2 Neo4j 索引
```cypher
// 在 Neo4j 浏览器执行
PROFILE MATCH (p:Person {name: '测试作者'})-[:撰写]->(a:Article)
RETURN count(a)
```

**预期**：执行时间 < 100ms，并且使用了索引

---

## 4. 其他优化建议

### 4.1 Redis 配置优化
```conf
# redis.conf
maxmemory 2gb
maxmemory-policy allkeys-lru
save ""          # 禁用RDB持久化（如果不需要持久化）
appendonly no     # 禁用AOF持久化（如果不需要持久化）
```

### 4.2 Neo4j 配置优化
```conf
# neo4j.conf
dbms.memory.heap.initial_size=1G
dbms.memory.heap.max_size=4G
dbms.memory.pagecache.size=2G
dbms.tx_state.max_off_heap_memory=1G
```

### 4.3 爬虫配置优化
```python
# crawler/settings.py
CONCURRENT_REQUESTS = 8           # 降低并发，减少Redis压力
DOWNLOAD_DELAY = 2                # 增加延迟，避免被封
AUTOTHROTTLE_ENABLED = True       # 自动限速
```

---

## 5. 问题排查

### Redis 内存还是很高？
1. 检查是否有旧的布隆过滤器 key：`redis-cli keys "bloom*"`
2. 删除不需要的 key：`redis-cli DEL "旧的key名"`
3. 检查 Redis 持久化文件大小
4. 考虑降低 BLOOM_FILTER_CAPACITY

### Neo4j 查询还是慢？
1. 确认索引已创建：`SHOW INDEXES`
2. 用 `PROFILE` 分析查询计划
3. 确保查询语句包含标签：`MATCH (n:Label {...})`
4. 考虑增加 `USING INDEX` 提示

---

## 6. 回滚方案

如果优化后有问题，可以快速回滚：

### 回滚到传统布隆过滤器
修改 `crawler/settings.py`:
```python
DUPEFILTER_CLASS = "crawler.dupefilter.BitMapBloomDupeFilter"
```

### 回滚到旧的 Neo4j 导入方式
修改 `knowledge_graph/neo4j_store.py`，改用逐行导入。
