from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..db import get_db
from ..models import Rating

router = APIRouter(prefix="/meta", tags=["meta"])

SOURCES_REAL = [
    {"name": "去哪儿城市景点数据集（349 城，33,174 条）", "license": "课程数据集，仅用于学习与研究", "use": "景点主数据：名称、地址、介绍、评分、门票、开放时间、建议游玩时长与季节、图片"},
    {"name": "中文维基百科 / Wikidata POI", "license": "CC BY-SA 4.0 / CC0", "use": "补充景点经纬度与城市中心点（仅取坐标，不采用其文本）"},
    {"name": "角色化模拟用户", "license": "本项目生成", "use": "按 8 类旅行人格生成偏好、评分与评论，评分带 source=simulated 标记"},
    {"name": "演示账号", "license": "本项目生成", "use": "9 个可登录的演示身份，评分带 source=demo 标记"},
]

SOURCES_MOCK = [
    {"name": "样例库（自动生成）", "license": "本项目生成", "use": "开发阶段的 15 城 184 个虚构景点与评分，用于联调"},
]

SOURCES_NOTE_REAL = [
    "景点条目来自去哪儿城市景点数据集，按链接与名称去重后每城保留信息最完整的前 N 条进入候选池。",
    "数据集本身没有经纬度：能按名称匹配到维基 POI 的用真实坐标，其余用城市中心点加确定性抖动（source 字段标注 qunar+poi / qunar+city）。",
    "评分与评论全部为模拟生成，仅用于演示推荐算法，不代表真实用户。",
    "距离为两点间直线距离，仅为估算。",
]


@router.get("/data-info")
def data_info(db: Session = Depends(get_db)):
    rows = db.execute(select(Rating.source, func.count()).group_by(Rating.source)).all()
    counts = {k or "unknown": int(v) for k, v in rows}
    total = sum(counts.values()) or 1
    real = settings.data_mode == "real"
    return {
        "data_mode": settings.data_mode,
        "rating_sources": counts,
        "real_ratio": round(counts.get("real", 0) / total, 4),
        "simulated_ratio": round((counts.get("simulated", 0) + counts.get("demo", 0)) / total, 4),
        "sources": SOURCES_REAL if real else SOURCES_MOCK,
        "notes": SOURCES_NOTE_REAL if real else ["样例库中的景点、用户、评分均为程序生成，仅用于联调。", "距离为两点间直线距离，仅为估算。"],
    }
