from abc import ABC, abstractmethod
from dataclasses import dataclass
import io
from pathlib import Path, PurePosixPath
import stat
import zipfile

from app.core.config import get_settings

_STRIPPED_NAMES = {"mvnw", "mvnw.cmd", "settings.xml"}
_ALLOWED_EXTENSIONS = {
    ".java",
    ".xml",
    ".properties",
    ".yml",
    ".yaml",
    ".json",
    ".txt",
    ".md",
    ".sql",
    ".csv",
    ".tsv",
    ".html",
    ".css",
    ".gitignore",
    ".gitkeep",
    ".editorconfig",
}
_ALLOWED_BASENAMES = {
    "pom.xml",
    "readme",
    "readme.md",
    "license",
    "license.txt",
    "mvnw",
    "mvnw.cmd",
    "settings.xml",
    ".gitignore",
    ".gitkeep",
}


@dataclass(frozen=True)
class RuleResult:
    """Outcome of a single ZipValidationRule check."""

    passed: bool
    reason: str | None = None


@dataclass(frozen=True)
class ValidationResult:
    """Aggregate result returned by ZipValidator."""

    valid: bool
    reason: str | None = None


@dataclass(frozen=True)
class ZipArchiveContext:
    """Archive metadata evaluated by ZipValidationRule strategies before extraction."""

    compressed_size: int
    infos: list[zipfile.ZipInfo]


class ZipValidationRule(ABC):
    """Strategy interface for archive security and Maven structure checks (NFR-3, R6)."""

    @abstractmethod
    def check(self, context: ZipArchiveContext) -> RuleResult:
        """Evaluate the rule against the archive metadata."""


class CompressedSizeRule(ZipValidationRule):
    def check(self, context: ZipArchiveContext) -> RuleResult:
        max_bytes = get_settings().zip_max_compressed_bytes
        if context.compressed_size > max_bytes:
            max_mb = max_bytes // (1024 * 1024)
            return RuleResult(
                passed=False,
                reason=f"Compressed ZIP exceeds {max_mb} MB limit",
            )
        return RuleResult(passed=True)


class UncompressedSizeRule(ZipValidationRule):
    def check(self, context: ZipArchiveContext) -> RuleResult:
        settings = get_settings()
        total_uncompressed = sum(max(info.file_size, 0) for info in context.infos)
        if total_uncompressed > settings.zip_max_uncompressed_bytes:
            max_mb = settings.zip_max_uncompressed_bytes // (1024 * 1024)
            return RuleResult(
                passed=False,
                reason=f"Uncompressed archive size exceeds {max_mb} MB limit",
            )

        # Zip-bomb compression ratio guard for archives >= 1 MB uncompressed
        if total_uncompressed >= 1024 * 1024:
            ratio = total_uncompressed / max(context.compressed_size, 1)
            if ratio > settings.zip_max_compression_ratio:
                return RuleResult(
                    passed=False,
                    reason="Archive rejected due to suspicious zip-bomb compression ratio",
                )
        return RuleResult(passed=True)


class EntryCountRule(ZipValidationRule):
    def check(self, context: ZipArchiveContext) -> RuleResult:
        max_entries = get_settings().zip_max_entries
        if len(context.infos) > max_entries:
            return RuleResult(
                passed=False,
                reason=f"Archive contains more than {max_entries} entries",
            )
        return RuleResult(passed=True)


class ZipSlipRule(ZipValidationRule):
    def check(self, context: ZipArchiveContext) -> RuleResult:
        for info in context.infos:
            normalized = info.filename.replace("\\", "/")
            if not normalized:
                continue
            if normalized.startswith("/") or (len(normalized) >= 2 and normalized[1] == ":"):
                return RuleResult(
                    passed=False,
                    reason=f"Zip Slip path traversal blocked: {info.filename}",
                )
            parts = PurePosixPath(normalized).parts
            if ".." in parts:
                return RuleResult(
                    passed=False,
                    reason=f"Zip Slip path traversal blocked: {info.filename}",
                )
        return RuleResult(passed=True)


class SymlinkRule(ZipValidationRule):
    def check(self, context: ZipArchiveContext) -> RuleResult:
        for info in context.infos:
            unix_mode = (info.external_attr >> 16) & 0o170000
            if unix_mode == stat.S_IFLNK:
                return RuleResult(
                    passed=False,
                    reason=f"Symbolic links are not permitted in ZIP archives: {info.filename}",
                )
        return RuleResult(passed=True)


class AllowedExtensionRule(ZipValidationRule):
    def check(self, context: ZipArchiveContext) -> RuleResult:
        for info in context.infos:
            if info.is_dir():
                continue
            normalized = info.filename.replace("\\", "/").strip("/")
            parts = PurePosixPath(normalized).parts
            if not parts:
                continue
            # Allow .mvn wrapper directory during validation (stripped upon extraction)
            if ".mvn" in parts:
                continue
            basename = parts[-1].lower()
            if basename in _ALLOWED_BASENAMES:
                continue
            suffix = PurePosixPath(basename).suffix.lower()
            if suffix not in _ALLOWED_EXTENSIONS:
                return RuleResult(
                    passed=False,
                    reason=f"Disallowed file type in archive: {info.filename}",
                )
        return RuleResult(passed=True)


class PomXmlRule(ZipValidationRule):
    def check(self, context: ZipArchiveContext) -> RuleResult:
        file_paths = [
            info.filename.replace("\\", "/").strip("/")
            for info in context.infos
            if not info.is_dir() and info.filename.strip("/")
        ]
        if any(path == "pom.xml" for path in file_paths):
            return RuleResult(passed=True)

        # Also accept standard GitHub/Maven zip wrapping everything in one root folder
        top_dirs = {PurePosixPath(path).parts[0] for path in file_paths if PurePosixPath(path).parts}
        if len(top_dirs) == 1:
            root_dir = next(iter(top_dirs))
            if any(path == f"{root_dir}/pom.xml" for path in file_paths):
                return RuleResult(passed=True)

        return RuleResult(
            passed=False,
            reason="Maven project must contain pom.xml at the project root",
        )


class ZipValidator:
    """Runs all ZipValidationRule strategies before anything is written to disk."""

    def __init__(self, rules: list[ZipValidationRule] | None = None) -> None:
        self.rules = rules or [
            CompressedSizeRule(),
            UncompressedSizeRule(),
            EntryCountRule(),
            ZipSlipRule(),
            SymlinkRule(),
            AllowedExtensionRule(),
            PomXmlRule(),
        ]

    def validate(self, archive_bytes: bytes) -> ValidationResult:
        if not archive_bytes:
            return ValidationResult(valid=False, reason="Uploaded ZIP file is empty")
        try:
            with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as zf:
                infos = zf.infolist()
        except zipfile.BadZipFile:
            return ValidationResult(valid=False, reason="Invalid or corrupted ZIP archive")

        context = ZipArchiveContext(compressed_size=len(archive_bytes), infos=infos)
        for rule in self.rules:
            result = rule.check(context)
            if not result.passed:
                return ValidationResult(valid=False, reason=result.reason)
        return ValidationResult(valid=True)


def extract_sanitized_zip(archive_bytes: bytes, destination: Path) -> None:
    """Safely extract a validated ZIP into an isolated destination, stripping Maven wrappers."""
    destination.mkdir(parents=True, exist_ok=True)
    dest_resolved = destination.resolve()

    with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as zf:
        infos = [info for info in zf.infolist() if not info.is_dir()]
        normalized_paths = [
            info.filename.replace("\\", "/").strip("/")
            for info in infos
            if info.filename.replace("\\", "/").strip("/")
        ]

        strip_prefix = ""
        if not any(path == "pom.xml" for path in normalized_paths):
            top_dirs = {PurePosixPath(p).parts[0] for p in normalized_paths if PurePosixPath(p).parts}
            if len(top_dirs) == 1:
                candidate = next(iter(top_dirs))
                if any(p == f"{candidate}/pom.xml" for p in normalized_paths):
                    strip_prefix = f"{candidate}/"

        for info in infos:
            rel_str = info.filename.replace("\\", "/").strip("/")
            if not rel_str:
                continue
            if strip_prefix and rel_str.startswith(strip_prefix):
                rel_str = rel_str[len(strip_prefix) :]
            if not rel_str:
                continue

            parts = PurePosixPath(rel_str).parts
            if ".mvn" in parts or parts[-1].lower() in _STRIPPED_NAMES:
                continue

            target = (dest_resolved / Path(*parts)).resolve()
            if not str(target).startswith(str(dest_resolved)):
                raise ValueError("Zip Slip detected during extraction")
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, target.open("wb") as dst:
                dst.write(src.read())
