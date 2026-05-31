from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional, List, Dict, Any
from pymongo.database import Database
from api.dependencies import get_mongodb_database
from analytics.time_series import TimeSeriesAnalyzer


router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/trend")
async def article_publish_trend(
    interval: str = Query('month', enum=['day', 'week', 'month', 'year']),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Database = Depends(get_mongodb_database)
):
    analyzer = TimeSeriesAnalyzer(db)
    data = analyzer.article_publish_trend(interval=interval, start_date=start_date, end_date=end_date)
    return {"interval": interval, "data": data}


@router.get("/author-heatmap")
async def author_activity_heatmap(
    year: Optional[int] = None,
    db: Database = Depends(get_mongodb_database)
):
    analyzer = TimeSeriesAnalyzer(db)
    data = analyzer.author_activity_heatmap(year=year)
    return data


@router.get("/tag-sankey")
async def tag_cooccurrence_sankey(
    top_n: int = Query(20, ge=5, le=100),
    db: Database = Depends(get_mongodb_database)
):
    analyzer = TimeSeriesAnalyzer(db)
    data = analyzer.tag_cooccurrence_sankey(top_n=top_n)
    return data


@router.get("/overview")
async def overview_statistics(db: Database = Depends(get_mongodb_database)):
    analyzer = TimeSeriesAnalyzer(db)
    return analyzer.overview_statistics()
