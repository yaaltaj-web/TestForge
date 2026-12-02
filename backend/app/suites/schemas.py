from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.suites.models import TestPriority, TestStatus

TestCaseSortBy = Literal["created_at", "updated_at", "title", "priority", "status"]
SortOrder = Literal["asc", "desc"]


def _clean_required_text(value: str, field_name: str, min_len: int, max_len: int) -> str:
    cleaned = value.strip()
    if len(cleaned) < min_len:
        raise ValueError(f"{field_name} must be at least {min_len} characters long")
    if len(cleaned) > max_len:
        raise ValueError(f"{field_name} must not exceed {max_len} characters")
    return cleaned


def _normalize_tags(tags: list[str] | None) -> list[str]:
    if tags is None:
        return []
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in tags:
        tag = raw.strip()
        if not tag:
            continue
        if len(tag) > 40:
            raise ValueError("Each tag must not exceed 40 characters")
        key = tag.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(tag)
    if len(cleaned) > 20:
        raise ValueError("A suite can have at most 20 tags")
    return cleaned


class TestSuiteCreate(BaseModel):
    """Payload for creating a test suite (FR-F2.1)."""

    title: str = Field(..., min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    tags: list[str] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return _clean_required_text(value, "Title", 2, 200)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str]) -> list[str]:
        return _normalize_tags(value)


class TestSuiteUpdate(BaseModel):
    """Payload for updating a test suite (FR-F2.1)."""

    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    tags: list[str] | None = Field(default=None)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_required_text(value, "Title", 2, 200)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _normalize_tags(value)


class TestCaseCreate(BaseModel):
    """Payload for creating a test case inside a suite (FR-F2.2)."""

    title: str = Field(..., min_length=2, max_length=200)
    steps: str = Field(..., min_length=1, max_length=10000)
    expected_result: str = Field(..., min_length=1, max_length=5000)
    priority: TestPriority = TestPriority.MEDIUM
    status: TestStatus = TestStatus.DRAFT

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return _clean_required_text(value, "Title", 2, 200)

    @field_validator("steps")
    @classmethod
    def validate_steps(cls, value: str) -> str:
        return _clean_required_text(value, "Steps", 1, 10000)

    @field_validator("expected_result")
    @classmethod
    def validate_expected_result(cls, value: str) -> str:
        return _clean_required_text(value, "Expected result", 1, 5000)


class TestCaseUpdate(BaseModel):
    """Payload for full or quick partial test case updates (FR-F2.2)."""

    title: str | None = Field(default=None, min_length=2, max_length=200)
    steps: str | None = Field(default=None, min_length=1, max_length=10000)
    expected_result: str | None = Field(default=None, min_length=1, max_length=5000)
    priority: TestPriority | None = None
    status: TestStatus | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_required_text(value, "Title", 2, 200)

    @field_validator("steps")
    @classmethod
    def validate_steps(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_required_text(value, "Steps", 1, 10000)

    @field_validator("expected_result")
    @classmethod
    def validate_expected_result(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_required_text(value, "Expected result", 1, 5000)


class TestCaseOut(BaseModel):
    """Serialized test case response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    suite_id: int
    title: str
    steps: str
    expected_result: str
    priority: TestPriority
    status: TestStatus
    created_at: datetime
    updated_at: datetime


class TestSuiteOut(BaseModel):
    """Serialized test suite summary response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    title: str
    description: str | None
    tags: list[str]
    test_case_count: int = 0
    created_at: datetime
    updated_at: datetime


class TestSuiteDetailOut(TestSuiteOut):
    """Serialized test suite detail including its test cases."""

    test_cases: list[TestCaseOut] = Field(default_factory=list)
