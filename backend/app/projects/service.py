from pathlib import Path
import re
import shutil

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.projects.models import Project, ProjectStatus
from app.projects.validator import ZipValidator, extract_sanitized_zip
from app.runs.sandbox_executor import SandboxExecutor


class ProjectValidationError(Exception):
    """Raised when uploaded ZIP fails pre-extraction security or Maven checks (400)."""


class ProjectCompileError(Exception):
    """Raised when an uploaded Maven project fails compilation (422)."""

    def __init__(self, message: str, compile_log: str, project_id: int) -> None:
        super().__init__(message)
        self.compile_log = compile_log
        self.project_id = project_id


class ProjectNotFoundError(Exception):
    """Raised when a requested project does not exist (404)."""


class ProjectForbiddenError(Exception):
    """Raised when accessing a project owned by another user (403)."""


class ProjectStateError(Exception):
    """Raised when an operation is invalid for the project's current state (400)."""


_PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)
_CLASS_RE = re.compile(r"\b(?:public\s+)?(?:abstract\s+|final\s+)?class\s+([A-Za-z_]\w*)")


def discover_java_classes(project_dir: Path) -> list[dict]:
    """Scan src/main/java for testable Java classes."""
    source_root = project_dir / "src" / "main" / "java"
    if not source_root.exists():
        source_root = project_dir

    discovered: list[dict] = []
    for java_file in sorted(source_root.rglob("*.java")):
        rel_path = java_file.relative_to(project_dir).as_posix()
        if rel_path.startswith("src/test/"):
            continue
        content = java_file.read_text(encoding="utf-8", errors="replace")
        pkg_match = _PACKAGE_RE.search(content)
        package_name = pkg_match.group(1) if pkg_match else ""
        cls_match = _CLASS_RE.search(content)
        simple_name = cls_match.group(1) if cls_match else java_file.stem
        fqcn = f"{package_name}.{simple_name}" if package_name else simple_name
        discovered.append(
            {
                "class_name": fqcn,
                "package_name": package_name,
                "file_path": rel_path,
            }
        )
    return discovered


class ProjectService:
    """Service layer for secure Java Maven project upload and class selection (F2)."""

    def __init__(
        self,
        zip_validator: ZipValidator | None = None,
        sandbox_executor: SandboxExecutor | None = None,
    ) -> None:
        self.zip_validator = zip_validator or ZipValidator()
        self.sandbox_executor = sandbox_executor or SandboxExecutor()

    def upload(self, db: Session, user_id: int, filename: str, archive_bytes: bytes) -> Project:
        """Validate ZIP before disk write, isolate per user, and verify compilation."""
        if not filename.lower().endswith(".zip"):
            raise ProjectValidationError("Only .zip Maven project archives are accepted")

        validation = self.zip_validator.validate(archive_bytes)
        if not validation.valid:
            raise ProjectValidationError(validation.reason or "Invalid ZIP archive")

        project_name = Path(filename).stem.strip() or "maven-project"
        project = Project(
            owner_id=user_id,
            name=project_name[:200],
            storage_path="",
            status=ProjectStatus.COMPILING,
            available_classes=[],
            selected_classes=[],
        )
        db.add(project)
        db.commit()
        db.refresh(project)

        storage_dir = Path(get_settings().storage_root) / str(user_id) / str(project.id)
        try:
            extract_sanitized_zip(archive_bytes, storage_dir)
        except Exception as exc:
            shutil.rmtree(storage_dir, ignore_errors=True)
            db.delete(project)
            db.commit()
            raise ProjectValidationError(f"Failed to extract archive safely: {exc}") from exc

        project.storage_path = str(storage_dir.resolve())
        compile_res = self.sandbox_executor.compile_project(storage_dir)
        project.compile_log = compile_res.compile_log

        if not compile_res.success:
            project.status = ProjectStatus.REJECTED
            db.commit()
            db.refresh(project)
            raise ProjectCompileError(
                "Project failed Maven compilation. Fix compiler errors before generating tests.",
                compile_log=compile_res.compile_log,
                project_id=project.id,
            )

        classes = discover_java_classes(storage_dir)
        project.available_classes = classes
        project.status = ProjectStatus.READY
        db.commit()
        db.refresh(project)
        return project

    def list_projects(self, db: Session, owner_id: int) -> list[Project]:
        """List only projects owned by the authenticated user (NFR-4)."""
        stmt = (
            select(Project)
            .where(Project.owner_id == owner_id)
            .order_by(Project.created_at.desc(), Project.id.desc())
        )
        return list(db.scalars(stmt).all())

    def get_project(self, db: Session, project_id: int, owner_id: int) -> Project:
        """Fetch an owned project, raising 404/403 on missing or unauthorized access."""
        project = db.get(Project, project_id)
        if project is None:
            raise ProjectNotFoundError("Project not found")
        if project.owner_id != owner_id:
            raise ProjectForbiddenError("You do not have access to this project")
        return project

    def select_classes(
        self,
        db: Session,
        project_id: int,
        owner_id: int,
        classes: list[str],
    ) -> Project:
        """Store selected classes/packages on a READY project (FR-5)."""
        project = self.get_project(db, project_id, owner_id)
        if project.status != ProjectStatus.READY:
            raise ProjectStateError("Classes can only be selected for compiled READY projects")

        valid_names = {entry["class_name"] for entry in (project.available_classes or [])}
        unknown = [cls_name for cls_name in classes if cls_name not in valid_names]
        if unknown:
            raise ProjectValidationError(
                f"Selected class(es) not found in project: {', '.join(unknown)}"
            )

        project.selected_classes = classes
        db.commit()
        db.refresh(project)
        return project

    def delete_project(self, db: Session, project_id: int, owner_id: int) -> None:
        """Delete an owned project and its isolated storage directory."""
        project = self.get_project(db, project_id, owner_id)
        storage_path = project.storage_path
        db.delete(project)
        db.commit()
        if storage_path:
            shutil.rmtree(Path(storage_path), ignore_errors=True)
