# 分布式爬虫与知识图谱可视化平台

基于 Scrapy-Redis、Neo4j、FastAPI 的分布式爬虫和知识图谱可视化系统。

## 功能特性

### 🕷️ 分布式爬虫
- **Scrapy + Scrapy-Redis**: 实现分布式爬取架构
- **布隆过滤器去重**: 使用 Redis 布隆过滤器高效去重
- **增量爬取**: 支持增量更新，只抓取更新的文章
- **多节点支持**: 可部署多个爬虫节点并行工作

### 📊 知识图谱
- **spaCy 实体识别**: 自动识别文章中的实体（人物、组织、技术等）
- **关系抽取**: 基于规则和依存句法分析抽取实体关系
- **RDF 三元组**: 生成标准的 RDF 三元组数据
- **Neo4j 存储**: 使用图数据库存储知识图谱

### 🌐 API 服务
- **FastAPI**: 高性能异步 API 框架
- **任务管理**: 爬取任务的创建、查询、管理
- **Cypher 查询**: 支持直接执行 Cypher 查询语句
- **数据导出**: 支持导出 D3.js 力导向图 JSON 格式

### 📈 任务调度
- **Celery**: 分布式任务队列
- **Flower**: 任务监控面板
- **定时任务**: 支持定时增量爬取

### 🎨 可视化
- **D3.js 力导向图**: 交互式知识图谱展示
- **节点搜索**: 支持节点关键词搜索
- **关系高亮**: 搜索结果高亮显示
- **缩放拖拽**: 支持图谱缩放和节点拖拽

## 系统架构

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Scrapy     │────▶│   Redis     │────▶│  MongoDB    │
│  分布式爬虫 │     │  (队列/去重)│     │  (文章存储) │
└─────────────┘     └─────────────┘     └─────────────┘
       │                   │                   │
       ▼                   ▼                   ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Celery     │     │  FastAPI    │     │  Neo4j      │
│  任务调度   │◀───▶│   API服务   │◀───▶│  图数据库   │
└─────────────┘     └─────────────┘     └─────────────┘
       │                   │
       ▼                   ▼
┌─────────────┐     ┌─────────────┐
│   Flower    │     │  D3.js 前端 │
│  任务监控   │     │   可视化    │
└─────────────┘     └─────────────┘
```

## 快速开始

### 环境要求
- Python 3.8+
- Docker & Docker Compose
- Node.js (可选，用于前端开发)

### 一键启动 (Windows)
```batch
start.bat
```

### 一键启动 (Linux/Mac)
```bash
chmod +x start.sh
./start.sh
```

### 手动启动

#### 1. 启动基础服务
```bash
docker-compose up -d
```

#### 2. 安装依赖
```bash
pip install -r requirements.txt
python -m spacy download zh_core_web_sm
```

#### 3. 启动 Celery Worker
```bash
celery -A scheduler.tasks worker --loglevel=info --concurrency=2
```

#### 4. 启动 Flower 监控
```bash
celery -A scheduler.tasks flower --port=5555
```

#### 5. 启动 FastAPI 服务
```bash
uvicorn api.main:app --host 0.0.0.0 --port=8000 --reload
```

## 访问地址

| 服务 | 地址 |
|------|------|
| API 文档 | http://localhost:8000/docs |
| 可视化界面 | http://localhost:8000/static/index.html |
| Flower 监控 | http://localhost:5555 |
| Neo4j 控制台 | http://localhost:7474 |

## API 接口

### 爬虫管理
- `POST /crawler/tasks` - 创建爬取任务
- `GET /crawler/tasks/{task_id}` - 获取任务状态
- `GET /crawler/articles` - 获取文章列表
- `GET /crawler/articles/{article_id}` - 获取文章详情
- `DELETE /crawler/articles/{article_id}` - 删除文章
- `GET /crawler/stats` - 获取爬虫统计

### 知识图谱
- `POST /graph/query` - 执行 Cypher 查询
- `GET /graph/data` - 获取图谱数据
- `GET /graph/statistics` - 获取图谱统计
- `GET /graph/export/d3` - 导出 D3.js 格式数据
- `POST /graph/update` - 更新知识图谱
- `GET /graph/search` - 搜索节点
- `GET /graph/neighbors` - 获取节点邻居
- `DELETE /graph/clear` - 清空知识图谱
- `POST /graph/indexes` - 创建索引

## 使用示例

### 1. 启动爬取任务
```python
import requests

response = requests.post(
    "http://localhost:8000/crawler/tasks",
    json={
        "start_urls": ["https://example.com/blog"],
        "allowed_domains": ["example.com"],
        "incremental": True
    }
)
print(response.json())
```

### 2. 执行 Cypher 查询
```python
import requests

response = requests.post(
    "http://localhost:8000/graph/query",
    json={
        "query": "MATCH (a:Article)-[:提及]->(t:Technology) RETURN a.name, t.name LIMIT 10"
    }
)
print(response.json())
```

### 3. 导出 D3.js 数据
```python
import requests

response = requests.get("http://localhost:8000/graph/export/d3?limit=1000")
graph_data = response.json()

# graph_data 格式:
# {
#   "nodes": [{"id": "...", "name": "...", "type": "...", "group": 1}],
#   "links": [{"source": "...", "target": "...", "relation": "...", "value": 1}]
# }
```

## 项目结构

```
tm31/
├── crawler/                    # 爬虫模块
│   ├── spiders/                # 爬虫
│   │   ├── tech_blog_spider.py # 技术博客爬虫
│   │   └── run_spider.py       # 爬虫运行脚本
│   ├── items.py                # 数据模型
│   ├── pipelines.py            # 数据管道
│   ├── middlewares.py          # 中间件
│   ├── dupefilter.py           # 布隆过滤器去重
│   └── settings.py             # 配置
├── knowledge_graph/            # 知识图谱模块
│   ├── entity_extractor.py     # 实体识别与关系抽取
│   └── neo4j_store.py          # Neo4j 存储
├── api/                        # API 服务
│   ├── routers/
│   │   ├── crawler.py          # 爬虫相关接口
│   │   └── graph.py            # 图谱相关接口
│   ├── models.py               # 请求/响应模型
│   ├── dependencies.py         # 依赖注入
│   └── main.py                 # API 入口
├── scheduler/                  # 任务调度
│   └── tasks.py                # Celery 任务
├── static/                     # 静态文件
│   └── index.html              # 前端可视化界面
├── config.py                   # 配置管理
├── docker-compose.yml          # Docker 编排
├── requirements.txt            # Python 依赖
├── start.sh                    # 启动脚本 (Linux)
└── start.bat                   # 启动脚本 (Windows)
```

## 配置说明

复制 `.env.example` 为 `.env` 并根据需要修改：

```env
REDIS_URL=redis://localhost:6379
MONGODB_URL=mongodb://localhost:27017
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=neo4j123456
CELERY_BROKER_URL=redis://localhost:6379/1
BLOOM_FILTER_CAPACITY=1000000
BLOOM_FILTER_ERROR_RATE=0.001
SPACY_MODEL=zh_core_web_sm
```

## 增量爬取

系统支持增量爬取，通过以下方式实现：
1. **发布时间过滤**: 比较文章发布时间，跳过旧文章
2. **内容哈希校验**: 对比内容 MD5 哈希，仅更新内容变化的文章
3. **Redis 时间戳**: 记录上次爬取时间，作为增量过滤基准

## 扩展开发

### 添加新的爬虫
1. 在 `crawler/spiders/` 目录下创建新的 Spider 类
2. 继承 `RedisSpider` 或 `Spider`
3. 实现 `parse` 和 `parse_article` 方法

### 自定义实体识别
修改 `knowledge_graph/entity_extractor.py` 中的：
- `_extract_tech_entities()` - 添加自定义技术关键词
- `extract_relations()` - 添加关系抽取规则

### 自定义前端
修改 `static/index.html` 中的 D3.js 可视化代码。

## 注意事项

1. **资源配置**: 爬虫和知识图谱构建是资源密集型任务，建议配置足够的内存
2. **爬虫礼仪**: 遵守目标网站的 `robots.txt`，合理设置爬取频率
3. **数据备份**: 定期备份 MongoDB 和 Neo4j 数据
4. **模型下载**: 首次运行需要下载 spaCy 中文模型

## License

MIT License
