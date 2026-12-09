from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import City, User, UserPreference
from ..schemas import LocationIn, ProfileUpdateIn
from ..services.recommender.service import CATEGORIES
from .deps import get_current_user
from .serializers import user_out

router = APIRouter(prefix="/users", tags=["users"])


@router.put("/me")
def update_me(body: ProfileUpdateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.nickname is not None:
        user.nickname = body.nickname
    if body.age_band is not None:
        user.age_band = body.age_band
    if body.gender is not None:
        user.gender = body.gender
    if body.city_id is not None:
        if db.get(City, body.city_id) is None:
            raise HTTPException(status_code=400, detail="城市不存在")
        user.city_id = body.city_id
    if body.categories is not None:
        bad = [c for c in body.categories if c not in CATEGORIES]
        if bad:
            raise HTTPException(status_code=400, detail=f"未知的景点类型：{bad}")
        pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
        if pref is None:
            pref = UserPreference(user_id=user.id)
            db.add(pref)
        pref.categories = body.categories
        if body.travel_style is not None:
            pref.travel_style = body.travel_style
    db.commit()
    db.refresh(user)
    return user_out(user, db.get(City, user.city_id) if user.city_id else None)


@router.post("/me/location")
def update_location(body: LocationIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """浏览器定位传经纬度；手动选城市传 city_id，两者都没有则清除定位。"""
    if body.lat is not None and body.lng is not None:
        user.last_lat, user.last_lng = body.lat, body.lng
    elif body.city_id is not None:
        city = db.get(City, body.city_id)
        if city is None:
            raise HTTPException(status_code=400, detail="城市不存在")
        user.city_id = city.id
        user.last_lat, user.last_lng = city.lat, city.lng
    else:
        user.last_lat, user.last_lng = None, None
    db.commit()
    db.refresh(user)
    return user_out(user, db.get(City, user.city_id) if user.city_id else None)
