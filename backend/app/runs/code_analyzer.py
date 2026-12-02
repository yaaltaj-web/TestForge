from dataclasses import dataclass, field
from pathlib import Path
import re


@dataclass(frozen=True)
class MethodInfo:
    """Extracted Java method structural details (FR-7)."""

    name: str
    return_type: str
    parameters: list[str]
    line_start: int
    conditions: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class BranchInfo:
    """Extracted branch/condition point inside a Java method (FR-7)."""

    method_name: str
    line_number: int
    branch_type: str
    condition: str


@dataclass(frozen=True)
class ClassAnalysis:
    """Complete structural analysis of a selected Java class."""

    class_name: str
    package_name: str
    file_path: str
    source_code: str
    line_count: int
    methods: list[MethodInfo]
    branches: list[BranchInfo]


class CodeAnalyzer:
    """Extracts methods, branches, and conditions from selected Java classes (FR-7)."""

    _PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)
    _METHOD_RE = re.compile(
        r"^\s*(?:public|protected|private)?\s*(?:static\s+)?(?:final\s+)?([\w<>[\], ?]+)\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*(?:throws\s+[\w.,\s]+)?\{"
    )
    _IF_RE = re.compile(r"\b(?:else\s+)?if\s*\(([^)]+)\)")
    _LOOP_RE = re.compile(r"\b(for|while)\s*\(([^)]+)\)")
    _CATCH_RE = re.compile(r"\bcatch\s*\(([^)]+)\)")
    _SWITCH_RE = re.compile(r"\bswitch\s*\(([^)]+)\)")
    _TERNARY_RE = re.compile(r"([^=;\n]+)\?[^:\n]+:[^;\n]+")

    def analyze_class(self, project_dir: Path, class_entry: dict) -> ClassAnalysis:
        """Analyze a Java source file, extracting methods, branches, and conditions."""
        file_path = project_dir / class_entry["file_path"]
        source = file_path.read_text(encoding="utf-8", errors="replace")
        lines = source.splitlines()

        pkg_match = self._PACKAGE_RE.search(source)
        package_name = pkg_match.group(1) if pkg_match else class_entry.get("package_name", "")

        methods: list[MethodInfo] = []
        branches: list[BranchInfo] = []
        current_method: str | None = None
        brace_depth = 0
        method_start_depth = 0

        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith("//") or stripped.startswith("*"):
                continue

            if current_method is None:
                m = self._METHOD_RE.match(line)
                if m:
                    ret_type = m.group(1).strip()
                    method_name = m.group(2).strip()
                    if ret_type not in {"class", "interface", "enum", "if", "for", "while", "switch"}:
                        params_raw = m.group(3).strip()
                        params = [p.strip() for p in params_raw.split(",") if p.strip()]
                        current_method = method_name
                        method_start_depth = brace_depth
                        methods.append(
                            MethodInfo(
                                name=method_name,
                                return_type=ret_type,
                                parameters=params,
                                line_start=idx,
                            )
                        )

            brace_depth += line.count("{") - line.count("}")

            if current_method is not None:
                for cond_match in self._IF_RE.finditer(line):
                    branches.append(
                        BranchInfo(
                            method_name=current_method,
                            line_number=idx,
                            branch_type="if",
                            condition=cond_match.group(1).strip(),
                        )
                    )
                for loop_match in self._LOOP_RE.finditer(line):
                    branches.append(
                        BranchInfo(
                            method_name=current_method,
                            line_number=idx,
                            branch_type=loop_match.group(1),
                            condition=loop_match.group(2).strip(),
                        )
                    )
                for catch_match in self._CATCH_RE.finditer(line):
                    branches.append(
                        BranchInfo(
                            method_name=current_method,
                            line_number=idx,
                            branch_type="catch",
                            condition=catch_match.group(1).strip(),
                        )
                    )
                for switch_match in self._SWITCH_RE.finditer(line):
                    branches.append(
                        BranchInfo(
                            method_name=current_method,
                            line_number=idx,
                            branch_type="switch",
                            condition=switch_match.group(1).strip(),
                        )
                    )
                if "?" in line and ":" in line and self._TERNARY_RE.search(line):
                    branches.append(
                        BranchInfo(
                            method_name=current_method,
                            line_number=idx,
                            branch_type="ternary",
                            condition=stripped,
                        )
                    )

                if brace_depth <= method_start_depth:
                    current_method = None

        # Attach conditions to their respective MethodInfo objects
        enriched_methods: list[MethodInfo] = []
        for method in methods:
            conds = [b.condition for b in branches if b.method_name == method.name]
            enriched_methods.append(
                MethodInfo(
                    name=method.name,
                    return_type=method.return_type,
                    parameters=method.parameters,
                    line_start=method.line_start,
                    conditions=conds,
                )
            )

        return ClassAnalysis(
            class_name=class_entry["class_name"],
            package_name=package_name,
            file_path=class_entry["file_path"],
            source_code=source,
            line_count=max(len(lines), 1),
            methods=enriched_methods,
            branches=branches,
        )
