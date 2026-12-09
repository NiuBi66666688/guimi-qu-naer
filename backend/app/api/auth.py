from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.security import create_token, hash_password, verify_password
from ..db import get_db
from ..models import Attraction, City, Rating, User, UserPreference
from ..schemas import DemoLoginIn, LoginIn, RegisterIn
from ..services.profile import CATEGORY_LABEL
from .deps import get_current_user
from .serializers import user_out

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_response(user: User, db: Session) -> dict:
    return {"access_token": create_token(user.id), "token_type": "bearer", "user": user_out(user, db.get(City, user.city_id) if user.city_id else None)}


@router.post("/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.username == body.username)):
        raise HTTPException(status_code=409, detail="用户名已被使用")
    if db.scalar(select(User).where(User.email == body.email)):
        raise HTTPException(status_code=409, detail="邮箱已被注册")
    user = User(
        username=body.username,
        email=body.email,
        password_hash=hash_password(body.password),
        nickname=body.nickname or body.username,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _token_response(user, db)


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    account = body.account.strip()
    user = db.scalar(select(User).where((User.username == account) | (User.email == account)))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="用户名或密码不正确")
    return _token_response(user, db)


@router.post("/demo-login")
def demo_login(body: DemoLoginIn, db: Session = Depends(get_db)):
    """预置演示账号一键登录，只对 is_seed 用户开放。"""
    user = db.scalar(select(User).where(User.username == body.username, User.is_seed.is_(True)))
    if user is None:
        raise HTTPException(status_code=404, detail="演示账号不存在")
    return _token_response(user, db)


@router.get("/seeds")
def seed_accounts(db: Session = Depends(get_db)):
    """首页“谁会来”卡片：演示账号的角色、城市、偏好标签。"""
    users = db.scalars(select(User).where(User.is_seed.is_(True)).order_by(User.id)).all()
    out = []
    for u in users:
        pref = db.scalar(select(UserPreference).where(UserPreference.user_id == u.id))
        cats = list(pref.categories) if pref and pref.categories else []
        city = db.get(City, u.city_id) if u.city_id else None
        ratings = db.scalar(select(func.count()).select_from(Rating).where(Rating.user_id == u.id))
        out.append(
            {
                "username": u.username,
                "role": u.seed_role or u.nickname,
                "title": u.seed_title,
                "city": city.name if city else None,
                "city_id": u.city_id,
                "labels": [CATEGORY_LABEL[c] for c in cats if c in CATEGORY_LABEL],
                "rating_count": int(ratings or 0),
            }
        )
    return out


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return user_out(user, db.get(City, user.city_id) if user.city_id else None)
