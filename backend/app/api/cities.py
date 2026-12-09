from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Attraction, City

router = APIRouter(prefix="/cities", tags=["cities"])


@router.get("")
def list_cities(db: Session = Depends(get_db)):
    rows = db.execute(
        select(City, func.count(Attraction.id))
        .outerjoin(Attraction, Attraction.city_id == City.id)
        .group_by(City.id)
        .order_by(City.tourism_heat.desc())
    ).all()
    return [
        {"city_id": c.id, "name": c.name, "province": c.province, "lat": c.lat, "lng": c.lng, "tourism_heat": c.tourism_heat, "attraction_count": n}
        for c, n in rows
    ]


@router.get("/{city_id}")
def city_detail(city_id: int, db: Session = Depends(get_db)):
    city = db.get(City, city_id)
    if city is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="城市不存在")
    return {"city_id": city.id, "name": city.name, "province": city.province, "lat": city.lat, "lng": city.lng}
