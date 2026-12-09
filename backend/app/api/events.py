from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Event, User
from ..schemas import EventIn, EventsBatchIn
from .deps import get_optional_user

router = APIRouter(prefix="/events", tags=["events"])

ALLOWED_TYPES = {"impression", "click", "favorite", "rate", "share"}


def _to_row(e: EventIn, user: User | None) -> Event:
    return Event(
        user_id=user.id if user else None,
        session_id=e.session_id,
        event_type=e.event_type if e.event_type in ALLOWED_TYPES else "click",
        attraction_id=e.attraction_id,
        algorithm=e.algorithm,
        experiment_id=e.experiment_id,
        experiment_group=e.experiment_group,
        position=e.position,
    )


@router.post("")
def track(body: EventIn, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    db.add(_to_row(body, user))
    db.commit()
    return {"ok": True}


@router.post("/batch")
def track_batch(body: EventsBatchIn, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    for e in body.events[:200]:
        db.add(_to_row(e, user))
    db.commit()
    return {"ok": True, "count": min(len(body.events), 200)}
