from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
import tempfile
import shutil
from xml.etree import ElementTree as ET

from app.core.config import get_settings


@dataclass(frozen=True)
class CompileResult:
    """Result of compiling a Maven project or generated test file."""

    success: bool
    compile_log: str


@dataclass(frozen=True)
class TestExecutionResult:
    """Result of executing JUnit 5 tests with JaCoCo inside the sandbox."""

    success: bool
    passed: int
    failed: int
    jacoco_xml: str
    error_message: str | None = None
    timed_out: bool = False


class SandboxExecutor:
    """Executes Maven compilation and JUnit/JaCoCo runs inside an isolated Docker sandbox."""

    _CLASS_DECL_RE = re.compile(r"\b(?:class|interface|enum|record)\s+([A-Za-z_]\w*)")
    _TEST_METHOD_RE = re.compile(r"@Test\b[\s\S]*?\bvoid\s+([A-Za-z_]\w*)\s*\(")

    def build_docker_command(self, project_copy_dir: Path, maven_args: list[str]) -> list[str]:
        """Construct the hardened Docker CLI command satisfying NFR-6 and R2."""
        settings = get_settings()
        return [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "--memory",
            f"{settings.sandbox_memory_mb}m",
            "--cpus",
            str(settings.sandbox_cpus),
            "--user",
            "1000:1000",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=256m",
            "-v",
            f"{project_copy_dir.resolve()}:/workspace:rw",
            "-w",
            "/workspace",
            settings.docker_sandbox_image,
            "mvn",
            "-o",
            *maven_args,
        ]

    def compile_project(self, project_dir: Path) -> CompileResult:
        """Verify that the uploaded Maven project compiles (FR-6)."""
        settings = get_settings()
        if settings.use_mock_sandbox:
            return self._mock_compile_project(project_dir)

        with tempfile.TemporaryDirectory(prefix="tf_compile_") as tmp_dir:
            copy_dir = Path(tmp_dir) / "project"
            shutil.copytree(project_dir, copy_dir)
            cmd = self.build_docker_command(copy_dir, ["test-compile"])
            return self._run_docker_compile(cmd, settings.sandbox_hard_kill_seconds)

    def compile_tests(self, project_dir: Path, test_sources: dict[str, str]) -> CompileResult:
        """Compile generated JUnit 5 test files against a copy of the project (FR-9)."""
        settings = get_settings()
        if settings.use_mock_sandbox:
            return self._mock_compile_tests(test_sources)

        with tempfile.TemporaryDirectory(prefix="tf_test_compile_") as tmp_dir:
            copy_dir = Path(tmp_dir) / "project"
            shutil.copytree(project_dir, copy_dir)
            for rel_path, content in test_sources.items():
                target = copy_dir / "src" / "test" / "java" / rel_path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            cmd = self.build_docker_command(copy_dir, ["test-compile"])
            return self._run_docker_compile(cmd, settings.sandbox_hard_kill_seconds)

    def run_tests(
        self,
        project_dir: Path,
        test_sources: dict[str, str],
        analyzed_line_counts: dict[str, int] | None = None,
        analyzed_branch_counts: dict[str, int] | None = None,
    ) -> TestExecutionResult:
        """Execute accepted JUnit 5 tests with Maven offline (-o) and JaCoCo (FR-10, FR-11)."""
        settings = get_settings()
        if settings.use_mock_sandbox:
            return self._mock_run_tests(
                project_dir=project_dir,
                test_sources=test_sources,
                analyzed_line_counts=analyzed_line_counts or {},
                analyzed_branch_counts=analyzed_branch_counts or {},
            )

        with tempfile.TemporaryDirectory(prefix="tf_run_") as tmp_dir:
            copy_dir = Path(tmp_dir) / "project"
            shutil.copytree(project_dir, copy_dir)
            for rel_path, content in test_sources.items():
                target = copy_dir / "src" / "test" / "java" / rel_path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            cmd = self.build_docker_command(copy_dir, ["test", "jacoco:report"])
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=settings.sandbox_hard_kill_seconds,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                return TestExecutionResult(
                    success=False,
                    passed=0,
                    failed=0,
                    jacoco_xml="",
                    error_message=(
                        f"Sandbox execution exceeded {settings.sandbox_hard_kill_seconds}s hard kill limit"
                    ),
                    timed_out=True,
                )
            except OSError as exc:
                return TestExecutionResult(
                    success=False,
                    passed=0,
                    failed=0,
                    jacoco_xml="",
                    error_message=f"Docker execution failed: {exc}",
                )

            passed, failed = self._parse_surefire_reports(copy_dir / "target" / "surefire-reports")
            jacoco_file = copy_dir / "target" / "site" / "jacoco" / "jacoco.xml"
            jacoco_xml = jacoco_file.read_text(encoding="utf-8") if jacoco_file.exists() else ""
            if proc.returncode != 0 and passed == 0 and failed == 0:
                return TestExecutionResult(
                    success=False,
                    passed=0,
                    failed=0,
                    jacoco_xml=jacoco_xml,
                    error_message=proc.stderr or proc.stdout or "Maven execution failed",
                )
            return TestExecutionResult(
                success=True,
                passed=passed,
                failed=failed,
                jacoco_xml=jacoco_xml,
            )

    def _run_docker_compile(self, cmd: list[str], timeout_seconds: int) -> CompileResult:
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
            output = "\n".join(part for part in [proc.stdout, proc.stderr] if part).strip()
            return CompileResult(success=proc.returncode == 0, compile_log=output or "OK")
        except subprocess.TimeoutExpired:
            return CompileResult(
                success=False,
                compile_log=f"Compilation timed out after {timeout_seconds}s",
            )
        except OSError as exc:
            return CompileResult(success=False, compile_log=f"Docker unavailable: {exc}")

    def _mock_compile_project(self, project_dir: Path) -> CompileResult:
        pom_file = project_dir / "pom.xml"
        if not pom_file.exists():
            return CompileResult(success=False, compile_log="[ERROR] Missing pom.xml at project root")

        java_files = list((project_dir / "src" / "main" / "java").rglob("*.java"))
        if not java_files:
            java_files = list(project_dir.rglob("*.java"))
        if not java_files:
            return CompileResult(
                success=False,
                compile_log="[ERROR] No Java source files found under src/main/java",
            )

        errors: list[str] = []
        for java_file in java_files:
            source = java_file.read_text(encoding="utf-8", errors="replace")
            rel = java_file.relative_to(project_dir)
            if "// COMPILE_ERROR" in source or "SYNTAX_ERROR" in source:
                errors.append(f"[ERROR] {rel}:1: simulated compiler error marker detected")
                continue
            if source.count("{") != source.count("}"):
                errors.append(f"[ERROR] {rel}: unbalanced curly braces in Java source")
                continue
            if not self._CLASS_DECL_RE.search(source):
                errors.append(f"[ERROR] {rel}: missing class, interface, enum, or record declaration")

        if errors:
            return CompileResult(success=False, compile_log="\n".join(errors))
        return CompileResult(
            success=True,
            compile_log=f"[INFO] Mock sandbox compiled {len(java_files)} Java source file(s) successfully.",
        )

    def _mock_compile_tests(self, test_sources: dict[str, str]) -> CompileResult:
        errors: list[str] = []
        for path, code in test_sources.items():
            if "// COMPILE_ERROR" in code or "UNRESOLVED_SYMBOL" in code:
                errors.append(f"[ERROR] {path}: cannot find symbol or simulated syntax error")
            elif code.count("{") != code.count("}"):
                errors.append(f"[ERROR] {path}: reached end of file while parsing (unbalanced braces)")
            elif "@Test" not in code:
                errors.append(f"[ERROR] {path}: no @Test methods found in JUnit 5 test class")
        if errors:
            return CompileResult(success=False, compile_log="\n".join(errors))
        return CompileResult(success=True, compile_log="[INFO] Test compilation succeeded.")

    def _mock_run_tests(
        self,
        project_dir: Path,
        test_sources: dict[str, str],
        analyzed_line_counts: dict[str, int],
        analyzed_branch_counts: dict[str, int],
    ) -> TestExecutionResult:
        passed = 0
        failed = 0
        for code in test_sources.values():
            methods = self._TEST_METHOD_RE.findall(code)
            for method_name in methods:
                if "// FAIL_TEST" in code or "fail(" in code:
                    failed += 1
                else:
                    passed += 1

        total_lines = max(sum(analyzed_line_counts.values()), 20)
        total_branches = max(sum(analyzed_branch_counts.values()), 6)
        # Deterministic realistic coverage proportional to accepted test count
        line_ratio = min(0.92, 0.45 + 0.08 * passed) if passed > 0 else 0.0
        branch_ratio = min(0.85, 0.35 + 0.07 * passed) if passed > 0 else 0.0
        covered_lines = int(round(total_lines * line_ratio))
        missed_lines = max(total_lines - covered_lines, 0)
        covered_branches = int(round(total_branches * branch_ratio))
        missed_branches = max(total_branches - covered_branches, 0)

        package_name = "com.example"
        main_files = list((project_dir / "src" / "main" / "java").rglob("*.java"))
        if main_files:
            first_src = main_files[0].read_text(encoding="utf-8", errors="replace")
            pkg_match = re.search(r"^\s*package\s+([\w.]+)\s*;", first_src, re.MULTILINE)
            if pkg_match:
                package_name = pkg_match.group(1)

        jacoco_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<report name="TestForge Mock Report">'
            f'<package name="{package_name.replace(".", "/")}">'
            '<class name="GeneratedTarget">'
            f'<counter type="LINE" missed="{missed_lines}" covered="{covered_lines}"/>'
            f'<counter type="BRANCH" missed="{missed_branches}" covered="{covered_branches}"/>'
            "</class>"
            "</package>"
            f'<counter type="LINE" missed="{missed_lines}" covered="{covered_lines}"/>'
            f'<counter type="BRANCH" missed="{missed_branches}" covered="{covered_branches}"/>'
            "</report>"
        )
        return TestExecutionResult(
            success=True,
            passed=passed,
            failed=failed,
            jacoco_xml=jacoco_xml,
        )

    @staticmethod
    def _parse_surefire_reports(reports_dir: Path) -> tuple[int, int]:
        if not reports_dir.exists():
            return 0, 0
        passed = 0
        failed = 0
        for xml_path in reports_dir.glob("TEST-*.xml"):
            tree = ET.parse(xml_path)
            root = tree.getroot()
            tests = int(root.attrib.get("tests", 0))
            failures = int(root.attrib.get("failures", 0))
            errors = int(root.attrib.get("errors", 0))
            skipped = int(root.attrib.get("skipped", 0))
            failed += failures + errors
            passed += max(tests - failures - errors - skipped, 0)
        return passed, failed
