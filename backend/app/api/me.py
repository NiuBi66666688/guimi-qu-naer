from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Attraction, City, Favorite, Rating, User
from ..services.profile import build_profile
from .deps import get_current_user

router = APIRouter(prefix="/me", tags=["me"])


@router.get("/profile")
def profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = build_profile(db, user)
    city = db.get(City, user.city_id) if user.city_id else None
    data["city"] = city.name if city else None
    return data


@router.get("/history")
def history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ratings = db.scalars(select(Rating).where(Rating.user_id == user.id).order_by(Rating.created_at.desc())).all()
    favs = db.scalars(select(Favorite).where(Favorite.user_id == user.id).order_by(Favorite.created_at.desc())).all()

    def brief(attraction_id: int) -> dict:
        a = db.get(Attraction, attraction_id)
        if a is None:
            return {}
        city = db.get(City, a.city_id)
        return {"attraction_id": a.id, "name": a.name, "category": a.category, "city": city.name if city else None, "avg_rating": a.avg_rating, "image_url": a.image_url}

    return {
        "ratings": [{**brief(r.attraction_id), "score": r.score, "created_at": r.created_at.isoformat()} for r in ratings],
        "favorites": [{**brief(f.attraction_id), "created_at": f.created_at.isoformat()} for f in favs],
    }
