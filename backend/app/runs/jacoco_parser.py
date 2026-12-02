from dataclasses import dataclass, field
from lxml import etree


@dataclass(frozen=True)
class CoverageReport:
    """Parsed JaCoCo line and branch coverage metrics (FR-11, FR-13)."""

    line_coverage: float
    branch_coverage: float
    lines_covered: int
    lines_missed: int
    branches_covered: int
    branches_missed: int
    uncovered_lines: list[tuple[str, int]] = field(default_factory=list)


class JaCoCoReportParser:
    """Hardened lxml parser for JaCoCo XML reports (prevents XXE)."""

    _PARSER = etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        dtd_validation=False,
        load_dtd=False,
    )

    @classmethod
    def parse(cls, xml_content: str) -> CoverageReport:
        if not xml_content.strip():
            return CoverageReport(
                line_coverage=0.0,
                branch_coverage=0.0,
                lines_covered=0,
                lines_missed=0,
                branches_covered=0,
                branches_missed=0,
            )

        root = etree.fromstring(xml_content.encode("utf-8"), parser=cls._PARSER)

        lines_covered = 0
        lines_missed = 0
        branches_covered = 0
        branches_missed = 0

        # Prefer root-level summary counters; fall back to summing package counters
        top_counters = root.findall("counter")
        counters = top_counters if top_counters else root.findall(".//counter")
        for counter in counters:
            ctype = counter.attrib.get("type")
            missed = int(counter.attrib.get("missed", 0))
            covered = int(counter.attrib.get("covered", 0))
            if ctype == "LINE":
                lines_covered += covered
                lines_missed += missed
            elif ctype == "BRANCH":
                branches_covered += covered
                branches_missed += missed

        uncovered: list[tuple[str, int]] = []
        for sourcefile in root.findall(".//sourcefile"):
            filename = sourcefile.attrib.get("name", "")
            for line_el in sourcefile.findall("line"):
                if int(line_el.attrib.get("ci", 0)) == 0 and int(line_el.attrib.get("mi", 0)) > 0:
                    uncovered.append((filename, int(line_el.attrib.get("nr", 0))))

        total_lines = lines_covered + lines_missed
        total_branches = branches_covered + branches_missed
        line_pct = round((lines_covered / total_lines) * 100.0, 2) if total_lines > 0 else 0.0
        branch_pct = (
            round((branches_covered / total_branches) * 100.0, 2)
            if total_branches > 0
            else 0.0
        )

        return CoverageReport(
            line_coverage=line_pct,
            branch_coverage=branch_pct,
            lines_covered=lines_covered,
            lines_missed=lines_missed,
            branches_covered=branches_covered,
            branches_missed=branches_missed,
            uncovered_lines=uncovered,
        )
