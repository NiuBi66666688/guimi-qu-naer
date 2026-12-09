from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Attraction, Favorite, Rating, User
from ..schemas import FavoriteIn, RatingIn
from ..services.recommender import recommender
from .deps import get_current_user

router = APIRouter(tags=["feedback"])


@router.post("/ratings")
def rate(body: RatingIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = db.get(Attraction, body.attraction_id)
    if a is None:
        raise HTTPException(status_code=404, detail="景点不存在")
    row = db.scalar(select(Rating).where(Rating.user_id == user.id, Rating.attraction_id == a.id))
    if row is None:
        row = Rating(user_id=user.id, attraction_id=a.id, score=body.score, source="demo" if user.is_seed else "real")
        db.add(row)
    else:
        row.score = body.score
        row.created_at = datetime.now(timezone.utc)
    # 平台评分用“原评分 × 原数量 + 新评分”的方式平滑更新，不被少量样本覆盖
    a.avg_rating = round((a.avg_rating * a.rating_count + body.score) / (a.rating_count + 1), 2)
    a.rating_count += 1
    db.commit()
    recommender.apply_rating(user.id, a.id, body.score)
    return {"ok": True, "score": body.score, "avg_rating": a.avg_rating, "rating_count": a.rating_count}


@router.post("/favorites")
def toggle_favorite(body: FavoriteIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if db.get(Attraction, body.attraction_id) is None:
        raise HTTPException(status_code=404, detail="景点不存在")
    row = db.scalar(select(Favorite).where(Favorite.user_id == user.id, Favorite.attraction_id == body.attraction_id))
    if row is None:
        db.add(Favorite(user_id=user.id, attraction_id=body.attraction_id))
        db.commit()
        return {"favorited": True}
    db.delete(row)
    db.commit()
    return {"favorited": False}


@router.get("/favorites/ids")
def favorite_ids(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(Favorite.attraction_id).where(Favorite.user_id == user.id)).all())
