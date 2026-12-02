from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.projects.models import ProjectStatus


class ClassInfo(BaseModel):
    """Discovered Java class metadata available for test generation."""

    class_name: str
    package_name: str
    file_path: str


class ProjectOut(BaseModel):
    """Serialized project summary response (FR-4..FR-6)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    name: str
    status: ProjectStatus
    available_classes: list[ClassInfo] = Field(default_factory=list)
    selected_classes: list[str] = Field(default_factory=list)
    compile_log: str | None = None
    created_at: datetime


class SelectClassesRequest(BaseModel):
    """Payload for PUT /projects/{id}/classes (FR-5)."""

    classes: list[str] = Field(..., min_length=1)

    @field_validator("classes")
    @classmethod
    def validate_classes(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in value:
            cls_name = item.strip()
            if cls_name and cls_name not in seen:
                seen.add(cls_name)
                cleaned.append(cls_name)
        if not cleaned:
            raise ValueError("Select at least one Java class to test")
        return cleaned
