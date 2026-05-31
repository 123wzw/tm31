from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from api.routers import crawler, graph, analytics, graph_edit

app = FastAPI(
    title="分布式爬虫与知识图谱可视化平台",
    description="基于 Scrapy-Redis、Neo4j、FastAPI 的分布式爬虫和知识图谱可视化系统",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(crawler.router)
app.include_router(graph.router)
app.include_router(analytics.router)
app.include_router(graph_edit.router)


@app.get("/")
async def root():
    return {
        "message": "分布式爬虫与知识图谱可视化平台",
        "version": "2.0.0",
        "docs": "/docs",
        "api_endpoints": {
            "crawler": "/crawler",
            "graph": "/graph",
            "analytics": "/analytics",
            "graph_edit": "/graph/edit"
        }
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


app.mount("/static", StaticFiles(directory="static"), name="static")
