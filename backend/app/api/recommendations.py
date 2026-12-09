from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import RecommendationLog, User, UserPreference
from ..services.explain import llm_explain, rule_reason
from ..services.profile import build_profile
from ..services.recommender import ALGORITHMS, ALGORITHM_LABELS, RecInput, recommender
from .deps import get_optional_user

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("")
async def recommendations(
    algorithm: str = "hybrid",
    k: int = Query(10, ge=1, le=50),
    lat: float | None = None,
    lng: float | None = None,
    city_id: int | None = None,
    explain: str = "rule",
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if algorithm not in ALGORITHMS:
        raise HTTPException(status_code=400, detail=f"algorithm 必须是 {ALGORITHMS} 之一")
    explicit: list[str] | None = None
    profile = None
    if user is not None:
        pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
        explicit = list(pref.categories) if pref and pref.categories else None
        profile = build_profile(db, user)
        if lat is None and user.last_lat is not None and user.last_lng is not None:
            lat, lng = user.last_lat, user.last_lng
        if city_id is None and lat is None and user.city_id:
            city_id = user.city_id

    items = recommender.recommend(
        RecInput(user_id=user.id if user else None, algorithm=algorithm, k=k, lat=lat, lng=lng, city_id=city_id, explicit_categories=explicit or [])
    )
    for it in items:
        it["reason"] = rule_reason(it)
        it["reason_source"] = "rule"
    if explain == "llm" and profile is not None:
        for it in items[:5]:
            text = await llm_explain(db, profile, it, it["reason"])
            if text:
                it["reason"], it["reason_source"] = text, "llm"

    if user is not None and items:
        db.add(RecommendationLog(user_id=user.id, algorithm=algorithm, items=[it["attraction_id"] for it in items]))
        db.commit()

    return {
        "algorithm": algorithm,
        "algorithm_label": ALGORITHM_LABELS[algorithm],
        "location": {"lat": lat, "lng": lng, "city_id": city_id},
        "fallback_note": items[0].get("fallback_note") if items else None,
        "items": items,
    }
