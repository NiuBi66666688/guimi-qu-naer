from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..db import get_db
from ..models import Rating

router = APIRouter(prefix="/meta", tags=["meta"])

SOURCES = [
    {"name": "Kaggle China City Attraction Details", "license": "Apache 2.0", "use": "景点主数据骨架"},
    {"name": "马蜂窝 POI 表", "license": "公开数据，仅课程研究", "use": "坐标补全与热度特征"},
    {"name": "去哪儿景点评论页", "license": "公开页面，遵守 robots 协议，仅课程研究", "use": "真实评论与评分"},
    {"name": "角色化模拟用户", "license": "本项目生成", "use": "补齐评分矩阵，带 source 标记"},
]


@router.get("/data-info")
def data_info(db: Session = Depends(get_db)):
    rows = db.execute(select(Rating.source, func.count()).group_by(Rating.source)).all()
    counts = {k or "unknown": int(v) for k, v in rows}
    total = sum(counts.values()) or 1
    return {
        "data_mode": settings.data_mode,
        "rating_sources": counts,
        "real_ratio": round(counts.get("real", 0) / total, 4),
        "simulated_ratio": round((counts.get("simulated", 0) + counts.get("demo", 0)) / total, 4),
        "sources": SOURCES,
        "notes": [
            "距离为两点间直线距离，仅为估算。",
            "模拟用户的年龄与性别由角色分布抽样，不代表真实用户。",
            "爬虫只抓取公开页面，仅用于课程学习与研究。",
        ],
    }
