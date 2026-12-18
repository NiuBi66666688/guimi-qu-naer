import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import EXPERIMENTS_DIR
from ..db import get_db
from ..models import User
from ..services.profile import build_profile
from ..services.recommender import ALGORITHMS, ALGORITHM_LABELS, RecInput, recommender
from .deps import get_current_user, get_optional_user

router = APIRouter(prefix="/lab", tags=["lab"])


@router.get("/compare")
def compare(
    user_id: int | None = None,
    k: int = 10,
    current: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """同一个用户下五种方法并排：选择当前用户、任意已有用户或预置演示账号。"""
    target = current
    if user_id is not None and (current is None or user_id != current.id):
        target = db.get(User, user_id)
        if target is None:
            raise HTTPException(status_code=404, detail="用户不存在")
    if target is None:
        # 未登录时默认用第一个演示账号做对比
        target = db.scalar(select(User).where(User.is_seed.is_(True)).order_by(User.id))
    if target is None:
        raise HTTPException(status_code=404, detail="没有可用的用户")
    lat, lng, city_id = target.last_lat, target.last_lng, target.city_id
    columns = []
    for algo in ALGORITHMS:
        items = recommender.recommend(RecInput(user_id=target.id, algorithm=algo, k=k, lat=lat, lng=lng, city_id=city_id))
        for it in items:
            it["reason"] = f"{it['category']}・评分{it['avg_rating']:g}"
        columns.append({"algorithm": algo, "label": ALGORITHM_LABELS[algo], "items": items})
    profile = build_profile(db, target)
    return {
        "user": {"id": target.id, "nickname": profile["nickname"], "labels": profile["labels"], "city": profile.get("city"), "is_seed": target.is_seed},
        "columns": columns,
    }


@router.get("/metrics")
def metrics(dataset: str = "tourism"):
    """离线评估结果：dataset=tourism（默认，智慧旅游数据集）或 movielens（MovieLens 100K）。"""
    files = {"tourism": "metrics.json", "movielens": "metrics_movielens.json"}
    if dataset not in files:
        raise HTTPException(status_code=404, detail="未知数据集")
    path = EXPERIMENTS_DIR / files[dataset]
    if not path.exists():
        return {"available": False, "dataset": dataset, "note": "离线评估尚未运行", "methods": [], "metrics": {}}
    return {"available": True, **json.loads(path.read_text(encoding="utf-8"))}


@router.get("/experiments")
def experiments(db: Session = Depends(get_db)):
    """A/B 看板（第三优先）：先返回结构，分流与统计在第 5 天接入。"""
    return {"available": False, "note": "A/B 实验将在提交后接入", "experiments": []}


@router.get("/users")
def list_users(q: str = "", db: Session = Depends(get_db)):
    stmt = select(User).order_by(User.id)
    if q:
        stmt = stmt.where(User.username.like(f"%{q}%") | User.nickname.like(f"%{q}%"))
    users = db.scalars(stmt.limit(20)).all()
    return [{"id": u.id, "username": u.username, "nickname": u.nickname, "is_seed": u.is_seed} for u in users]
