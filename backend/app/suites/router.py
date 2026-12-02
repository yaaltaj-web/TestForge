from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.core.database import get_db
from app.suites.models import TestPriority, TestStatus, TestSuite
from app.suites.schemas import (
    SortOrder,
    TestCaseCreate,
    TestCaseOut,
    TestCaseSortBy,
    TestCaseUpdate,
    TestSuiteCreate,
    TestSuiteDetailOut,
    TestSuiteOut,
    TestSuiteUpdate,
)
from app.suites.service import (
    SuiteForbiddenError,
    SuiteNotFoundError,
    SuiteService,
    TestCaseNotFoundError,
)

router = APIRouter(prefix="/api/v1", tags=["Test Suites & Test Cases"])


def _to_suite_out(suite: TestSuite, case_count: int) -> TestSuiteOut:
    return TestSuiteOut(
        id=suite.id,
        owner_id=suite.owner_id,
        title=suite.title,
        description=suite.description,
        tags=list(suite.tags or []),
        test_case_count=case_count,
        created_at=suite.created_at,
        updated_at=suite.updated_at,
    )


def _handle_domain_error(exc: Exception) -> HTTPException:
    if isinstance(exc, (SuiteNotFoundError, TestCaseNotFoundError)):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, SuiteForbiddenError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/suites", response_model=list[TestSuiteOut])
def list_suites(
    q: str | None = Query(default=None, description="Search suites by title or description"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TestSuiteOut]:
    """List test suites owned by the authenticated user (FR-F2.1)."""
    rows = SuiteService.list_suites(db=db, owner_id=current_user.id, q=q)
    return [_to_suite_out(suite, count) for suite, count in rows]


@router.post("/suites", response_model=TestSuiteOut, status_code=status.HTTP_201_CREATED)
def create_suite(
    payload: TestSuiteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TestSuiteOut:
    """Create a new test suite for the authenticated user (FR-F2.1)."""
    suite = SuiteService.create_suite(db=db, owner_id=current_user.id, payload=payload)
    return _to_suite_out(suite, 0)


@router.get("/suites/{suite_id}", response_model=TestSuiteDetailOut)
def get_suite(
    suite_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TestSuiteDetailOut:
    """View a single owned test suite and its test cases (FR-F2.1, FR-F2.4)."""
    try:
        suite = SuiteService.get_suite_detail(
            db=db, suite_id=suite_id, owner_id=current_user.id
        )
    except (SuiteNotFoundError, SuiteForbiddenError) as exc:
        raise _handle_domain_error(exc) from exc

    cases = [TestCaseOut.model_validate(tc) for tc in suite.test_cases]
    return TestSuiteDetailOut(
        id=suite.id,
        owner_id=suite.owner_id,
        title=suite.title,
        description=suite.description,
        tags=list(suite.tags or []),
        test_case_count=len(cases),
        created_at=suite.created_at,
        updated_at=suite.updated_at,
        test_cases=cases,
    )


@router.put("/suites/{suite_id}", response_model=TestSuiteOut)
@router.patch("/suites/{suite_id}", response_model=TestSuiteOut)
def update_suite(
    suite_id: int,
    payload: TestSuiteUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TestSuiteOut:
    """Update an owned test suite (FR-F2.1, FR-F2.4)."""
    try:
        suite, count = SuiteService.update_suite(
            db=db, suite_id=suite_id, owner_id=current_user.id, payload=payload
        )
    except (SuiteNotFoundError, SuiteForbiddenError) as exc:
        raise _handle_domain_error(exc) from exc
    return _to_suite_out(suite, count)


@router.delete("/suites/{suite_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_suite(
    suite_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an owned test suite and cascade-delete its test cases (FR-F2.1)."""
    try:
        SuiteService.delete_suite(db=db, suite_id=suite_id, owner_id=current_user.id)
    except (SuiteNotFoundError, SuiteForbiddenError) as exc:
        raise _handle_domain_error(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/suites/{suite_id}/test-cases", response_model=list[TestCaseOut])
def list_test_cases(
    suite_id: int,
    status_filter: TestStatus | None = Query(default=None, alias="status"),
    priority_filter: TestPriority | None = Query(default=None, alias="priority"),
    q: str | None = Query(default=None, description="Search title, steps, or expected_result"),
    sort_by: TestCaseSortBy = Query(default="created_at"),
    sort_order: SortOrder = Query(default="desc"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TestCaseOut]:
    """List, filter, search, and sort test cases in an owned suite (FR-F2.3)."""
    try:
        cases = SuiteService.list_test_cases(
            db=db,
            suite_id=suite_id,
            owner_id=current_user.id,
            status=status_filter,
            priority=priority_filter,
            q=q,
            sort_by=sort_by,
            sort_order=sort_order,
        )
    except (SuiteNotFoundError, SuiteForbiddenError) as exc:
        raise _handle_domain_error(exc) from exc
    return [TestCaseOut.model_validate(tc) for tc in cases]


@router.post(
    "/suites/{suite_id}/test-cases",
    response_model=TestCaseOut,
    status_code=status.HTTP_201_CREATED,
)
def create_test_case(
    suite_id: int,
    payload: TestCaseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TestCaseOut:
    """Create a test case inside an owned test suite (FR-F2.2)."""
    try:
        test_case = SuiteService.create_test_case(
            db=db, suite_id=suite_id, owner_id=current_user.id, payload=payload
        )
    except (SuiteNotFoundError, SuiteForbiddenError) as exc:
        raise _handle_domain_error(exc) from exc
    return TestCaseOut.model_validate(test_case)


@router.get("/test-cases/{case_id}", response_model=TestCaseOut)
def get_test_case(
    case_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TestCaseOut:
    """Get a single test case owned by the authenticated user (FR-F2.4)."""
    try:
        test_case = SuiteService.get_test_case(
            db=db, case_id=case_id, owner_id=current_user.id
        )
    except (TestCaseNotFoundError, SuiteForbiddenError) as exc:
        raise _handle_domain_error(exc) from exc
    return TestCaseOut.model_validate(test_case)


@router.put("/test-cases/{case_id}", response_model=TestCaseOut)
@router.patch("/test-cases/{case_id}", response_model=TestCaseOut)
def update_test_case(
    case_id: int,
    payload: TestCaseUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TestCaseOut:
    """Update a test case or quickly change its status/priority (FR-F2.2)."""
    try:
        test_case = SuiteService.update_test_case(
            db=db, case_id=case_id, owner_id=current_user.id, payload=payload
        )
    except (TestCaseNotFoundError, SuiteForbiddenError) as exc:
        raise _handle_domain_error(exc) from exc
    return TestCaseOut.model_validate(test_case)


@router.delete("/test-cases/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test_case(
    case_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an owned test case (FR-F2.2, FR-F2.4)."""
    try:
        SuiteService.delete_test_case(db=db, case_id=case_id, owner_id=current_user.id)
    except (TestCaseNotFoundError, SuiteForbiddenError) as exc:
        raise _handle_domain_error(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
