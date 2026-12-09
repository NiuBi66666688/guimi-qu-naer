import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Attraction, City, Review
from ..services.recommender import recommender
from .serializers import attraction_out, review_out

router = APIRouter(prefix="/attractions", tags=["attractions"])


@router.get("")
def list_attractions(
    q: str | None = None,
    category: str | None = None,
    city_id: int | None = None,
    sort: str = "popularity",
    page: int = Query(1, ge=1),
    size: int = Query(12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    stmt = select(Attraction, City).join(City, City.id == Attraction.city_id)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Attraction.name.like(like), Attraction.address.like(like), Attraction.tags.like(like)))
    if category:
        stmt = stmt.where(Attraction.category == category)
    if city_id:
        stmt = stmt.where(Attraction.city_id == city_id)
    order = {"popularity": Attraction.popularity.desc(), "rating": Attraction.avg_rating.desc(), "name": Attraction.name}.get(sort, Attraction.popularity.desc())
    stmt = stmt.order_by(order)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(stmt.offset((page - 1) * size).limit(size)).all()
    return {"total": total, "page": page, "size": size, "items": [attraction_out(a, c) for a, c in rows]}


@router.get("/{attraction_id}")
def attraction_detail(attraction_id: int, db: Session = Depends(get_db)):
    a = db.get(Attraction, attraction_id)
    if a is None:
        raise HTTPException(status_code=404, detail="景点不存在")
    return attraction_out(a, db.get(City, a.city_id))


@router.get("/{attraction_id}/similar")
def similar(attraction_id: int, k: int = 6, db: Session = Depends(get_db)):
    a = db.get(Attraction, attraction_id)
    if a is None:
        raise HTTPException(status_code=404, detail="景点不存在")
    idx = recommender.item_pos.get(attraction_id)
    if idx is None or not recommender.loaded:
        return []
    sims = 0.6 * recommender.C_type[idx] @ recommender.C_type.T + 0.4 * recommender.C_text[idx] @ recommender.C_text.T
    sims = np.asarray(sims.todense()).ravel() if hasattr(sims, "todense") else np.asarray(sims).ravel()
    sims[idx] = -1
    order = np.argsort(-sims)[:k]
    out = []
    for i in order:
        if sims[i] <= 0:
            continue
        it = recommender.items[i]
        out.append({"attraction_id": it.id, "name": it.name, "category": it.category, "city": it.city, "image_url": it.image_url, "avg_rating": it.avg_rating, "similarity": round(float(sims[i]), 3)})
    return out


@router.get("/{attraction_id}/reviews")
def reviews(attraction_id: int, limit: int = 10, db: Session = Depends(get_db)):
    rows = db.scalars(select(Review).where(Review.attraction_id == attraction_id).order_by(Review.created_at.desc()).limit(limit)).all()
    return [review_out(r) for r in rows]


@router.get("/{attraction_id}/reviews/summary")
def review_summary(attraction_id: int, db: Session = Depends(get_db)):
    a = db.get(Attraction, attraction_id)
    if a is None:
        raise HTTPException(status_code=404, detail="景点不存在")
    rows = db.scalars(select(Review).where(Review.attraction_id == attraction_id)).all()
    buckets = {"5": 0, "4": 0, "3": 0, "2": 0, "1": 0}
    for r in rows:
        buckets[str(int(round(r.score)))] += 1
    keywords = [t for t, _ in sorted({t: sum(t in (r.content or "") for r in rows) for t in (a.tags or [])}.items(), key=lambda kv: -kv[1])]
    return {"total": len(rows), "buckets": buckets, "keywords": keywords, "samples": [r.content for r in rows[:3]]}
