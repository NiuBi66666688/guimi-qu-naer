"""ORM 对象到接口字典。"""

from ..models import Attraction, City, Review, User


def user_out(user: User, city: City | None = None) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "nickname": user.nickname or user.username,
        "age_band": user.age_band,
        "gender": user.gender,
        "city_id": user.city_id,
        "city": city.name if city else None,
        "is_seed": user.is_seed,
        "seed_role": user.seed_role,
        "seed_title": user.seed_title,
        "has_location": user.last_lat is not None and user.last_lng is not None,
    }


def attraction_out(a: Attraction, city: City | None = None) -> dict:
    return {
        "attraction_id": a.id,
        "name": a.name,
        "category": a.category,
        "tags": list(a.tags or []),
        "description": a.description,
        "address": a.address,
        "city_id": a.city_id,
        "city": city.name if city else None,
        "lat": a.lat,
        "lng": a.lng,
        "image_url": a.image_url,
        "avg_rating": a.avg_rating,
        "rating_count": a.rating_count,
        "ticket_price": a.ticket_price,
        "open_hours": a.open_hours,
        "suggested_duration": a.suggested_duration,
        "suggested_seasons": list(a.suggested_seasons or []),
        "popularity": a.popularity,
    }


def review_out(r: Review) -> dict:
    return {
        "id": r.id,
        "score": r.score,
        "content": r.content,
        "created_at": r.created_at.isoformat(),
        "source": r.source,
    }
