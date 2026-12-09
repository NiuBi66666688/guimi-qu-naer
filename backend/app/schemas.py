from pydantic import BaseModel, Field


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    email: str = Field(min_length=5, max_length=128)
    password: str = Field(min_length=8, max_length=64)
    nickname: str = ""


class LoginIn(BaseModel):
    account: str  # 用户名或邮箱
    password: str


class DemoLoginIn(BaseModel):
    username: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class ProfileUpdateIn(BaseModel):
    nickname: str | None = None
    age_band: str | None = None
    gender: str | None = None
    city_id: int | None = None
    categories: list[str] | None = None
    travel_style: str | None = None


class LocationIn(BaseModel):
    lat: float | None = None
    lng: float | None = None
    city_id: int | None = None


class RatingIn(BaseModel):
    attraction_id: int
    score: float = Field(ge=1, le=5)


class FavoriteIn(BaseModel):
    attraction_id: int


class EventIn(BaseModel):
    session_id: str = ""
    event_type: str
    attraction_id: int | None = None
    algorithm: str = ""
    experiment_id: str = ""
    experiment_group: str = ""
    position: int = 0


class EventsBatchIn(BaseModel):
    events: list[EventIn]
