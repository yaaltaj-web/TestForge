from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.core.database import get_db
from app.projects.schemas import ClassInfo, ProjectOut, SelectClassesRequest
from app.projects.service import (
    ProjectCompileError,
    ProjectForbiddenError,
    ProjectNotFoundError,
    ProjectService,
    ProjectStateError,
    ProjectValidationError,
)

router = APIRouter(prefix="/projects", tags=["Java Projects (F2)"])
_project_service = ProjectService()


def _handle_project_error(exc: Exception) -> HTTPException:
    if isinstance(exc, ProjectNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ProjectForbiddenError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, ProjectCompileError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": str(exc),
                "compile_log": exc.compile_log,
                "project_id": exc.project_id,
            },
        )
    if isinstance(exc, (ProjectValidationError, ProjectStateError)):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("", response_model=list[ProjectOut])
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProjectOut]:
    """List projects owned by the authenticated user (NFR-4)."""
    projects = _project_service.list_projects(db=db, owner_id=current_user.id)
    return [ProjectOut.model_validate(p) for p in projects]


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def upload_project(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Upload, security-validate, isolate, and compile a Maven ZIP archive (FR-4, FR-6)."""
    archive_bytes = await file.read()
    try:
        project = _project_service.upload(
            db=db,
            user_id=current_user.id,
            filename=file.filename or "project.zip",
            archive_bytes=archive_bytes,
        )
    except (ProjectValidationError, ProjectCompileError) as exc:
        raise _handle_project_error(exc) from exc

    return ProjectOut.model_validate(project)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Retrieve an owned project's status, compile log, and classes."""
    try:
        project = _project_service.get_project(
            db=db, project_id=project_id, owner_id=current_user.id
        )
    except (ProjectNotFoundError, ProjectForbiddenError) as exc:
        raise _handle_project_error(exc) from exc
    return ProjectOut.model_validate(project)


@router.get("/{project_id}/classes", response_model=list[ClassInfo])
def list_project_classes(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ClassInfo]:
    """List discoverable classes for an owned project (FR-5)."""
    try:
        project = _project_service.get_project(
            db=db, project_id=project_id, owner_id=current_user.id
        )
    except (ProjectNotFoundError, ProjectForbiddenError) as exc:
        raise _handle_project_error(exc) from exc
    return [ClassInfo.model_validate(item) for item in (project.available_classes or [])]


@router.put("/{project_id}/classes", response_model=ProjectOut)
def select_project_classes(
    project_id: int,
    payload: SelectClassesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Save selected classes to be targeted by test generation (FR-5)."""
    try:
        project = _project_service.select_classes(
            db=db,
            project_id=project_id,
            owner_id=current_user.id,
            classes=payload.classes,
        )
    except (
        ProjectNotFoundError,
        ProjectForbiddenError,
        ProjectValidationError,
        ProjectStateError,
    ) as exc:
        raise _handle_project_error(exc) from exc
    return ProjectOut.model_validate(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an owned project and its isolated files."""
    try:
        _project_service.delete_project(
            db=db, project_id=project_id, owner_id=current_user.id
        )
    except (ProjectNotFoundError, ProjectForbiddenError) as exc:
        raise _handle_project_error(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
