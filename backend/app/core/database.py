from collections.abc import Generator
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings


class Base(DeclarativeBase):
    """Base SQLAlchemy declarative class for all TestForge models."""


def build_engine(settings: Settings | None = None) -> Engine:
    """Create the SQLAlchemy engine for mock local mode or configured MySQL 8."""
    cfg = settings or get_settings()
    if cfg.use_mock_db:
        return create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

    connect_args = {}
    if cfg.database_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    return create_engine(
        cfg.database_url,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


engine = build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def configure_database(settings: Settings | None = None) -> None:
    """Reinitialize module engine/sessionmaker when settings change."""
    global engine, SessionLocal
    engine = build_engine(settings)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and close it after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
