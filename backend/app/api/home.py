from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Attraction, City, Rating, Review, User

router = APIRouter(tags=["home"])


@router.get("/home/stats")
def home_stats(db: Session = Depends(get_db)):
    return {
        "attractions": db.scalar(select(func.count()).select_from(Attraction)) or 0,
        "cities": db.scalar(select(func.count()).select_from(City)) or 0,
        "users": db.scalar(select(func.count()).select_from(User)) or 0,
        "ratings": db.scalar(select(func.count()).select_from(Rating)) or 0,
        "reviews": db.scalar(select(func.count()).select_from(Review)) or 0,
    }
