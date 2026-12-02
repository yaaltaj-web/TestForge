from sqlalchemy import select

from app.auth.models import User
from app.core import database
from app.core.config import get_settings
from app.suites.models import TestCase, TestSuite  # noqa: F401 - ensure all tables registered


def init_mock_db_if_enabled() -> None:
    """Initialize in-memory tables and seed the default dev user when USE_MOCK_DB=true."""
    settings = get_settings()
    if not settings.use_mock_db:
        return

    database.Base.metadata.create_all(bind=database.engine)

    normalized_email = settings.dev_default_email.strip().lower()
    with database.SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == normalized_email))
        if existing is None:
            dev_user = User(
                name=settings.dev_default_name,
                email=normalized_email,
                role="user",
            )
            dev_user.hash_password(settings.dev_default_password)
            db.add(dev_user)
            db.commit()
