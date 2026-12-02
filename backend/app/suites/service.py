from datetime import datetime, timezone

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.suites.models import TestCase, TestPriority, TestStatus, TestSuite
from app.suites.schemas import (
    SortOrder,
    TestCaseCreate,
    TestCaseSortBy,
    TestCaseUpdate,
    TestSuiteCreate,
    TestSuiteUpdate,
)


class SuiteNotFoundError(Exception):
    """Raised when a requested test suite does not exist."""


class SuiteForbiddenError(Exception):
    """Raised when a user accesses a test suite they do not own."""


class TestCaseNotFoundError(Exception):
    """Raised when a requested test case does not exist."""


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class SuiteService:
    """Repository and business logic for Test Suites & Test Cases (Feature F2)."""

    @staticmethod
    def _get_owned_suite(db: Session, suite_id: int, owner_id: int) -> TestSuite:
        suite = db.get(TestSuite, suite_id)
        if suite is None:
            raise SuiteNotFoundError("Test suite not found")
        if suite.owner_id != owner_id:
            raise SuiteForbiddenError("You do not have access to this test suite")
        return suite

    @staticmethod
    def _get_owned_test_case(db: Session, case_id: int, owner_id: int) -> TestCase:
        stmt = (
            select(TestCase)
            .options(selectinload(TestCase.suite))
            .where(TestCase.id == case_id)
        )
        test_case = db.scalar(stmt)
        if test_case is None:
            raise TestCaseNotFoundError("Test case not found")
        if test_case.suite.owner_id != owner_id:
            raise SuiteForbiddenError("You do not have access to this test case")
        return test_case

    @staticmethod
    def list_suites(
        db: Session,
        owner_id: int,
        q: str | None = None,
    ) -> list[tuple[TestSuite, int]]:
        """List suites owned by the authenticated user with case counts."""
        count_subquery = (
            select(TestCase.suite_id, func.count(TestCase.id).label("case_count"))
            .group_by(TestCase.suite_id)
            .subquery()
        )
        stmt = (
            select(
                TestSuite,
                func.coalesce(count_subquery.c.case_count, 0).label("test_case_count"),
            )
            .outerjoin(count_subquery, TestSuite.id == count_subquery.c.suite_id)
            .where(TestSuite.owner_id == owner_id)
        )
        if q and q.strip():
            pattern = f"%{_escape_like(q.strip())}%"
            stmt = stmt.where(
                or_(
                    TestSuite.title.ilike(pattern, escape="\\"),
                    TestSuite.description.ilike(pattern, escape="\\"),
                )
            )
        stmt = stmt.order_by(TestSuite.updated_at.desc(), TestSuite.id.desc())
        rows = db.execute(stmt).all()
        return [(row[0], int(row[1])) for row in rows]

    @staticmethod
    def create_suite(db: Session, owner_id: int, payload: TestSuiteCreate) -> TestSuite:
        """Create a new test suite owned by the authenticated user."""
        now = datetime.now(timezone.utc)
        suite = TestSuite(
            owner_id=owner_id,
            title=payload.title,
            description=payload.description,
            tags=payload.tags,
            created_at=now,
            updated_at=now,
        )
        db.add(suite)
        db.commit()
        db.refresh(suite)
        return suite

    @staticmethod
    def get_suite_detail(db: Session, suite_id: int, owner_id: int) -> TestSuite:
        """Fetch an owned suite along with its test cases."""
        stmt = (
            select(TestSuite)
            .options(selectinload(TestSuite.test_cases))
            .where(TestSuite.id == suite_id)
        )
        suite = db.scalar(stmt)
        if suite is None:
            raise SuiteNotFoundError("Test suite not found")
        if suite.owner_id != owner_id:
            raise SuiteForbiddenError("You do not have access to this test suite")
        return suite

    @staticmethod
    def update_suite(
        db: Session,
        suite_id: int,
        owner_id: int,
        payload: TestSuiteUpdate,
    ) -> tuple[TestSuite, int]:
        """Update an owned test suite and return it with its test case count."""
        suite = SuiteService._get_owned_suite(db, suite_id, owner_id)
        updates = payload.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(suite, field, value)
        suite.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(suite)

        count = db.scalar(
            select(func.count(TestCase.id)).where(TestCase.suite_id == suite.id)
        )
        return suite, int(count or 0)

    @staticmethod
    def delete_suite(db: Session, suite_id: int, owner_id: int) -> None:
        """Delete an owned test suite and cascade-delete its test cases."""
        suite = SuiteService._get_owned_suite(db, suite_id, owner_id)
        db.delete(suite)
        db.commit()

    @staticmethod
    def list_test_cases(
        db: Session,
        suite_id: int,
        owner_id: int,
        status: TestStatus | None = None,
        priority: TestPriority | None = None,
        q: str | None = None,
        sort_by: TestCaseSortBy = "created_at",
        sort_order: SortOrder = "desc",
    ) -> list[TestCase]:
        """List, filter, search, and sort test cases inside an owned suite."""
        SuiteService._get_owned_suite(db, suite_id, owner_id)

        stmt = select(TestCase).where(TestCase.suite_id == suite_id)
        if status is not None:
            stmt = stmt.where(TestCase.status == status)
        if priority is not None:
            stmt = stmt.where(TestCase.priority == priority)
        if q and q.strip():
            pattern = f"%{_escape_like(q.strip())}%"
            stmt = stmt.where(
                or_(
                    TestCase.title.ilike(pattern, escape="\\"),
                    TestCase.steps.ilike(pattern, escape="\\"),
                    TestCase.expected_result.ilike(pattern, escape="\\"),
                )
            )

        priority_rank = case(
            (TestCase.priority == TestPriority.LOW, 1),
            (TestCase.priority == TestPriority.MEDIUM, 2),
            (TestCase.priority == TestPriority.HIGH, 3),
            else_=0,
        )
        sort_columns = {
            "created_at": TestCase.created_at,
            "updated_at": TestCase.updated_at,
            "title": func.lower(TestCase.title),
            "priority": priority_rank,
            "status": TestCase.status,
        }
        sort_expr = sort_columns[sort_by]
        order_clause = sort_expr.asc() if sort_order == "asc" else sort_expr.desc()
        stmt = stmt.order_by(order_clause, TestCase.id.desc())

        return list(db.scalars(stmt).all())

    @staticmethod
    def create_test_case(
        db: Session,
        suite_id: int,
        owner_id: int,
        payload: TestCaseCreate,
    ) -> TestCase:
        """Create a new test case inside an owned suite."""
        suite = SuiteService._get_owned_suite(db, suite_id, owner_id)
        now = datetime.now(timezone.utc)
        test_case = TestCase(
            suite_id=suite.id,
            title=payload.title,
            steps=payload.steps,
            expected_result=payload.expected_result,
            priority=payload.priority,
            status=payload.status,
            created_at=now,
            updated_at=now,
        )
        suite.updated_at = now
        db.add(test_case)
        db.commit()
        db.refresh(test_case)
        return test_case

    @staticmethod
    def get_test_case(db: Session, case_id: int, owner_id: int) -> TestCase:
        """Retrieve a single test case if owned by the user."""
        return SuiteService._get_owned_test_case(db, case_id, owner_id)

    @staticmethod
    def update_test_case(
        db: Session,
        case_id: int,
        owner_id: int,
        payload: TestCaseUpdate,
    ) -> TestCase:
        """Update an owned test case (supports full edits or quick status/priority)."""
        test_case = SuiteService._get_owned_test_case(db, case_id, owner_id)
        updates = payload.model_dump(exclude_unset=True)
        now = datetime.now(timezone.utc)
        for field, value in updates.items():
            if value is not None:
                setattr(test_case, field, value)
        test_case.updated_at = now
        test_case.suite.updated_at = now
        db.commit()
        db.refresh(test_case)
        return test_case

    @staticmethod
    def delete_test_case(db: Session, case_id: int, owner_id: int) -> None:
        """Delete an owned test case."""
        test_case = SuiteService._get_owned_test_case(db, case_id, owner_id)
        test_case.suite.updated_at = datetime.now(timezone.utc)
        db.delete(test_case)
        db.commit()
