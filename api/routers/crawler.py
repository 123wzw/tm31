from fastapi import APIRouter, Depends, HTTPException
from typing import List
from datetime import datetime
from pymongo.database import Database
from api.models import CrawlTaskRequest, CrawlTaskResponse, ArticleResponse, TaskStatusResponse
from api.dependencies import get_mongodb_database
from bson import ObjectId


router = APIRouter(prefix="/crawler", tags=["crawler"])


@router.post("/tasks", response_model=CrawlTaskResponse)
async def create_crawl_task(request: CrawlTaskRequest):
    from scheduler.tasks import crawl_website
    
    task = crawl_website.delay(
        start_urls=request.start_urls,
        allowed_domains=request.allowed_domains,
        incremental=request.incremental
    )
    
    return CrawlTaskResponse(
        task_id=task.id,
        status="PENDING",
        start_urls=request.start_urls,
        created_at=datetime.utcnow()
    )


@router.get("/tasks/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: str):
    from celery.result import AsyncResult
    from scheduler.tasks import celery
    
    result = AsyncResult(task_id, app=celery)
    
    response = TaskStatusResponse(
        task_id=task_id,
        status=result.status,
        result=result.result if result.ready() else None,
        date_done=result.date_done if result.ready() else None
    )
    
    return response


@router.get("/articles", response_model=List[ArticleResponse])
async def get_articles(
    skip: int = 0,
    limit: int = 50,
    db: Database = Depends(get_mongodb_database)
):
    articles = list(db.articles.find().skip(skip).limit(limit).sort("crawled_at", -1))
    return articles


@router.get("/articles/{article_id}", response_model=ArticleResponse)
async def get_article(article_id: str, db: Database = Depends(get_mongodb_database)):
    article = db.articles.find_one({"article_id": article_id})
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    return article


@router.delete("/articles/{article_id}")
async def delete_article(article_id: str, db: Database = Depends(get_mongodb_database)):
    result = db.articles.delete_one({"article_id": article_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Article not found")
    return {"message": "Article deleted successfully"}


@router.get("/stats")
async def get_crawler_stats(db: Database = Depends(get_mongodb_database)):
    total_articles = db.articles.count_documents({})
    recent_articles = list(db.articles.find().sort("crawled_at", -1).limit(10))
    tags_count = {}
    
    for article in db.articles.find():
        for tag in article.get("tags", []):
            tags_count[tag] = tags_count.get(tag, 0) + 1
    
    top_tags = sorted(tags_count.items(), key=lambda x: x[1], reverse=True)[:10]
    
    return {
        "total_articles": total_articles,
        "recent_articles": [
            {"title": a["title"], "crawled_at": a["crawled_at"]}
            for a in recent_articles
        ],
        "top_tags": [{"tag": t[0], "count": t[1]} for t in top_tags]
    }
