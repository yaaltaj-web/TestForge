from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import DateTime, Enum as SAEnum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class RunStatus(str, Enum):
    """Lifecycle states of a TestRun (State Machine & Class Diagram)."""

    QUEUED = "QUEUED"
    GENERATING = "GENERATING"
    REPAIRING = "REPAIRING"
    EXECUTING = "EXECUTING"
    REFINING = "REFINING"
    COMPLETED = "COMPLETED"
    STOPPED = "STOPPED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ScenarioType(str, Enum):
    """Test scenario categories required by FR-8."""

    NORMAL = "normal"
    BOUNDARY = "boundary"
    EXCEPTIONAL = "exceptional"


class GeneratedTestStatus(str, Enum):
    """Acceptance status of a generated JUnit 5 test case (FR-9, FR-16)."""

    ACCEPTED = "accepted"
    DISCARDED = "discarded"
    REJECTED = "rejected"


class TestRun(Base):
    """Test generation and execution run entity (F3)."""

    __tablename__ = "test_runs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[RunStatus] = mapped_column(
        SAEnum(
            RunStatus,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
            length=20,
        ),
        nullable=False,
        default=RunStatus.QUEUED,
    )
    target_coverage: Mapped[float] = mapped_column(Float, nullable=False, default=80.0)
    max_iterations: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    token_budget: Mapped[int] = mapped_column(Integer, nullable=False, default=50000)
    tokens_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stop_reason: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    project = relationship("Project", back_populates="test_runs")
    owner = relationship("User", back_populates="test_runs")
    iterations = relationship(
        "IterationMetrics",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="IterationMetrics.iteration_index.asc()",
    )
    generated_tests = relationship(
        "GeneratedTest",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="GeneratedTest.id.asc()",
    )


class IterationMetrics(Base):
    """Per-iteration execution and JaCoCo coverage metrics (FR-11, FR-12)."""

    __tablename__ = "iteration_metrics"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("test_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    iteration_index: Mapped[int] = mapped_column(Integer, nullable=False)
    line_coverage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    branch_coverage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    passed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tests_accepted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tests_rejected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    run = relationship("TestRun", back_populates="iterations")


class GeneratedTest(Base):
    """Individual JUnit 5 test case generated for a TestRun (FR-8, FR-9)."""

    __tablename__ = "generated_tests"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("test_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    class_name: Mapped[str] = mapped_column(String(255), nullable=False)
    method_name: Mapped[str] = mapped_column(String(255), nullable=False)
    scenario_type: Mapped[ScenarioType] = mapped_column(
        SAEnum(
            ScenarioType,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
            length=20,
        ),
        nullable=False,
    )
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[GeneratedTestStatus] = mapped_column(
        SAEnum(
            GeneratedTestStatus,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
            length=20,
        ),
        nullable=False,
        default=GeneratedTestStatus.ACCEPTED,
    )
    reject_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    run = relationship("TestRun", back_populates="generated_tests")
