import logging

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from .core.config import settings
from .models import Base, City

log = logging.getLogger(__name__)

engine = create_engine(settings.database_url, connect_args={"check_same_thread": False}, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_conn, _record):
    dbapi_conn.execute("PRAGMA foreign_keys=ON")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """建表；mock 模式下若库为空则生成样例数据。"""
    Base.metadata.create_all(engine)
    if settings.data_mode == "mock":
        with SessionLocal() as db:
            if db.get(City, 1) is None:
                from . import sample_data

                log.info("sample database empty, seeding...")
                sample_data.seed_all(db)
                db.commit()
                log.info("sample database seeded")
