from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ProjectStatus(str, Enum):
    """Lifecycle states of an uploaded Java Maven project (Backend Class Diagram)."""

    UPLOADING = "UPLOADING"
    VALIDATING = "VALIDATING"
    COMPILING = "COMPILING"
    READY = "READY"
    REJECTED = "REJECTED"


class Project(Base):
    """Uploaded Maven project entity isolated per user (F2, NFR-4)."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[ProjectStatus] = mapped_column(
        SAEnum(
            ProjectStatus,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
            length=20,
        ),
        nullable=False,
        default=ProjectStatus.UPLOADING,
    )
    available_classes: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    selected_classes: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    compile_log: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    owner = relationship("User", back_populates="projects")
    test_runs = relationship(
        "TestRun",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="TestRun.id.desc()",
    )
