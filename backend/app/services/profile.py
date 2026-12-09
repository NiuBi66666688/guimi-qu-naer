"""用户画像：偏好向量、标签、统计。"""

from __future__ import annotations

from datetime import datetime

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Attraction, City, Favorite, Rating, User, UserPreference
from .recommender.service import CATEGORIES, CAT_INDEX

CATEGORY_LABEL = {
    "自然风光": "山水控",
    "历史古迹": "历史文化控",
    "古镇古村": "古镇漫游党",
    "宗教文化": "古刹寻访者",
    "博物馆与展馆": "博物馆常客",
    "主题乐园": "乐园玩家",
    "城市地标": "城市打卡族",
    "休闲公园": "公园散步党",
    "民俗体验": "民俗体验控",
    "红色旅游": "红色旅游迷",
}


def preference_vector(db: Session, user_id: int | None, explicit: list[str] | None = None) -> np.ndarray:
    """10 维类型偏好向量，权重 (r-3)/2：高分正向，低分负向。"""
    vec = np.zeros(len(CATEGORIES), dtype=np.float32)
    if user_id is not None:
        rows = db.execute(
            select(Attraction.category, Rating.score)
            .join(Rating, Rating.attraction_id == Attraction.id)
            .where(Rating.user_id == user_id)
        ).all()
        wsum = 0.0
        for category, score in rows:
            idx = CAT_INDEX.get(category)
            if idx is None:
                continue
            w = (float(score) - 3.0) / 2.0
            vec[idx] += w
            wsum += abs(w)
        if wsum > 0:
            vec /= wsum
            return vec
    if explicit:
        cats = [CAT_INDEX[c] for c in explicit if c in CAT_INDEX]
        if cats:
            vec[:] = 0.0
            vec[cats] = 1.0 / len(cats)
    return vec


def build_profile(db: Session, user: User) -> dict:
    ratings = db.scalars(select(Rating).where(Rating.user_id == user.id)).all()
    favorites = db.scalars(select(Favorite).where(Favorite.user_id == user.id)).all()
    pref_row = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    explicit = list(pref_row.categories) if pref_row and pref_row.categories else []

    vec = preference_vector(db, user.id, explicit)
    order = np.argsort(-vec)
    labels: list[str] = []
    for idx in order[:3]:
        if vec[idx] > 0.05:
            labels.append(CATEGORY_LABEL[CATEGORIES[idx]])
    if len(ratings) >= 20:
        labels.append("资深点评家")
    elif len(ratings) >= 5:
        labels.append("认真打分的人")
    if len(favorites) >= 5:
        labels.append("收藏达人")
    if user.age_band == "18-24":
        labels.append("年轻出发")
    if user.city_id and ratings:
        city = db.get(City, user.city_id)
        if city:
            near = 0
            for r in ratings:
                a = db.get(Attraction, r.attraction_id)
                if a and a.city_id == city.id:
                    near += 1
            if near / len(ratings) >= 0.6:
                labels.append("周末短途党")
    labels = list(dict.fromkeys(labels)) or ["刚出发的旅行者"]

    category_counts = {}
    for r in ratings:
        a = db.get(Attraction, r.attraction_id)
        if a:
            category_counts[a.category] = category_counts.get(a.category, 0) + 1

    updated = [r.created_at for r in ratings] + [f.created_at for f in favorites]
    updated_at = max(updated).isoformat() if updated else user.created_at.isoformat()

    return {
        "user_id": user.id,
        "nickname": user.nickname or user.username,
        "age_band": user.age_band,
        "gender": user.gender,
        "city_id": user.city_id,
        "is_seed": user.is_seed,
        "seed_role": user.seed_role,
        "seed_title": user.seed_title,
        "preference_vector": {c: round(float(vec[i]), 4) for i, c in enumerate(CATEGORIES)},
        "explicit_preferences": explicit,
        "labels": labels,
        "stats": {
            "rating_count": len(ratings),
            "favorite_count": len(favorites),
            "avg_score": round(float(np.mean([r.score for r in ratings])), 2) if ratings else None,
            "category_counts": category_counts,
            "distinct_categories": len(category_counts),
        },
        "updated_at": updated_at,
    }
