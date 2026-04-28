from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import settings


def _build_engine(url: str):
    return create_engine(url, future=True, echo=False, pool_pre_ping=True)


def _connect_engine(engine):
    with engine.connect() as conn:
        return conn


engine = _build_engine(settings.DATABASE_URL)
try:
    _connect_engine(engine)
except OperationalError as exc:
    fallback_url = settings.SQLITE_FALLBACK
    if fallback_url and fallback_url != settings.DATABASE_URL:
        print(
            "WARNING: Could not connect to primary database. "
            f"Falling back to SQLite at {fallback_url}. Error: {exc}"
        )
        engine = _build_engine(fallback_url)
    else:
        raise

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()
