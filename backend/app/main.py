import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import attractions, auth, cities, events, home, lab, me, meta, ratings, recommendations, users  # noqa: F401
from .core.config import settings
from .db import init_db
from .services.recommender import recommender

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    recommender.load()
    yield


app = FastAPI(title="闺蜜去哪儿 API", version="0.1.0", description="智慧旅游推荐系统后端", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.allow_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def data_mode_header(request, call_next):
    response = await call_next(request)
    response.headers["X-Data-Mode"] = settings.data_mode
    return response


for router in (auth.router, users.router, cities.router, attractions.router, recommendations.router, ratings.router, me.router, events.router, lab.router, home.router, meta.router):
    app.include_router(router, prefix="/api")


@app.get("/api/health")
def health():
    return {"ok": True, "data_mode": settings.data_mode, "items": len(recommender.items)}
