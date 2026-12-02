from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import hash_password as bcrypt_hash_password
from app.core.security import verify_password as bcrypt_verify_password


class User(Base):
    """User account entity aligned with the Backend Class Diagram (Feature F1)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False, default="user")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    test_suites = relationship(
        "TestSuite",
        back_populates="owner",
        cascade="all, delete-orphan",
    )

    def verify_password(self, plain: str) -> bool:
        """Check a plaintext password against this user's stored bcrypt hash."""
        return bcrypt_verify_password(plain, self.password_hash)

    def hash_password(self, plain: str) -> str:
        """Hash and assign a plaintext password using bcrypt (cost >= 10)."""
        self.password_hash = bcrypt_hash_password(plain)
        return self.password_hash
