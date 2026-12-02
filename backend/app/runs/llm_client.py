from abc import ABC, abstractmethod
from dataclasses import dataclass
import json
import time
import urllib.error
import urllib.request

from app.core.config import get_settings
from app.runs.code_analyzer import ClassAnalysis


@dataclass(frozen=True)
class LlmGeneratedTest:
    """Single structured JUnit 5 test item returned by LLMClient."""

    class_name: str
    method_name: str
    scenario_type: str  # normal | boundary | exceptional
    explanation: str
    code: str


@dataclass(frozen=True)
class LlmResponse:
    """Structured response and token accounting from an LLM call."""

    tests: list[LlmGeneratedTest]
    tokens_used: int


class LLMClient(ABC):
    """Provider-agnostic interface for test generation and repair (FR-8, FR-9)."""

    @abstractmethod
    def generate_tests(self, analysis: ClassAnalysis, sanitized_code: str) -> LlmResponse:
        """Generate JUnit 5 tests covering normal, boundary, and exceptional scenarios."""

    @abstractmethod
    def repair_test(
        self,
        test_item: LlmGeneratedTest,
        compiler_errors: str,
        sanitized_code: str,
    ) -> tuple[LlmGeneratedTest, int]:
        """Attempt to repair a non-compiling JUnit 5 test and return (repaired_test, tokens)."""


class MockLLMClient(LLMClient):
    """Deterministic local/dev LLMClient producing JUnit 5 tests without an API key."""

    def generate_tests(self, analysis: ClassAnalysis, sanitized_code: str) -> LlmResponse:
        simple_class = analysis.class_name.split(".")[-1]
        pkg_line = f"package {analysis.package_name};\n\n" if analysis.package_name else ""
        target_methods = analysis.methods or []
        tests: list[LlmGeneratedTest] = []

        if not target_methods:
            test_code = (
                f"{pkg_line}import org.junit.jupiter.api.Test;\n"
                "import static org.junit.jupiter.api.Assertions.*;\n\n"
                f"class {simple_class}Test {{\n"
                "    @Test\n"
                f"    void {simple_class[0].lower() + simple_class[1:]}NormalBehaviorTest() {{\n"
                f"        assertNotNull({simple_class}.class);\n"
                "    }\n"
                "}\n"
            )
            tests.append(
                LlmGeneratedTest(
                    class_name=analysis.class_name,
                    method_name=f"{simple_class}NormalBehaviorTest",
                    scenario_type="normal",
                    explanation=f"Verifies basic instantiation/class contract for {simple_class}.",
                    code=test_code,
                )
            )
            return LlmResponse(tests=tests, tokens_used=320)

        for method in target_methods:
            sample_args = self._build_sample_args(method.parameters, mode="normal")
            boundary_args = self._build_sample_args(method.parameters, mode="boundary")
            invocation = f"instance.{method.name}({sample_args})"
            boundary_invocation = f"instance.{method.name}({boundary_args})"

            normal_code = (
                f"{pkg_line}import org.junit.jupiter.api.Test;\n"
                "import static org.junit.jupiter.api.Assertions.*;\n\n"
                f"class {simple_class}_{method.name}NormalTest {{\n"
                "    @Test\n"
                f"    void {method.name}_normalScenario() {{\n"
                f"        {simple_class} instance = new {simple_class}();\n"
                + (
                    f"        {invocation};\n        assertTrue(true);\n"
                    if method.return_type == "void"
                    else f"        var result = {invocation};\n        assertNotNull(result);\n"
                )
                + "    }\n}\n"
            )
            tests.append(
                LlmGeneratedTest(
                    class_name=analysis.class_name,
                    method_name=f"{method.name}_normalScenario",
                    scenario_type="normal",
                    explanation=f"Covers normal execution path for {simple_class}.{method.name}.",
                    code=normal_code,
                )
            )

            # Support optional test marker in source to exercise compile-repair loop (FR-9)
            boundary_code = (
                f"{pkg_line}import org.junit.jupiter.api.Test;\n"
                "import static org.junit.jupiter.api.Assertions.*;\n\n"
                f"class {simple_class}_{method.name}BoundaryTest {{\n"
                "    @Test\n"
                f"    void {method.name}_boundaryScenario() {{\n"
                + ("        // COMPILE_ERROR simulated initial defect\n" if "// SIMULATE_REPAIR" in sanitized_code else "")
                + f"        {simple_class} instance = new {simple_class}();\n"
                + (
                    f"        {boundary_invocation};\n        assertTrue(true);\n"
                    if method.return_type == "void"
                    else f"        var result = {boundary_invocation};\n        assertNotNull(result);\n"
                )
                + "    }\n}\n"
            )
            tests.append(
                LlmGeneratedTest(
                    class_name=analysis.class_name,
                    method_name=f"{method.name}_boundaryScenario",
                    scenario_type="boundary",
                    explanation=f"Checks boundary inputs and conditional branches for {simple_class}.{method.name}.",
                    code=boundary_code,
                )
            )

            exceptional_code = (
                f"{pkg_line}import org.junit.jupiter.api.Test;\n"
                "import static org.junit.jupiter.api.Assertions.*;\n\n"
                f"class {simple_class}_{method.name}ExceptionalTest {{\n"
                "    @Test\n"
                f"    void {method.name}_exceptionalScenario() {{\n"
                + ("        // COMPILE_ERROR unfixable marker\n" if "// UNFIXABLE_TEST" in sanitized_code else "")
                + f"        {simple_class} instance = new {simple_class}();\n"
                "        assertNotNull(instance);\n"
                "    }\n}\n"
            )
            tests.append(
                LlmGeneratedTest(
                    class_name=analysis.class_name,
                    method_name=f"{method.name}_exceptionalScenario",
                    scenario_type="exceptional",
                    explanation=f"Verifies exceptional/invalid input guard behavior for {simple_class}.{method.name}.",
                    code=exceptional_code,
                )
            )

        return LlmResponse(tests=tests, tokens_used=450 * max(len(target_methods), 1))

    def repair_test(
        self,
        test_item: LlmGeneratedTest,
        compiler_errors: str,
        sanitized_code: str,
    ) -> tuple[LlmGeneratedTest, int]:
        if "// UNFIXABLE_TEST" in sanitized_code:
            return test_item, 150
        fixed_code = test_item.code.replace("// COMPILE_ERROR simulated initial defect\n", "")
        return (
            LlmGeneratedTest(
                class_name=test_item.class_name,
                method_name=test_item.method_name,
                scenario_type=test_item.scenario_type,
                explanation=test_item.explanation,
                code=fixed_code,
            ),
            180,
        )

    @staticmethod
    def _build_sample_args(parameters: list[str], mode: str) -> str:
        args: list[str] = []
        for param in parameters:
            p_type = param.split()[0] if param.split() else "int"
            if p_type in {"int", "Integer"}:
                args.append("0" if mode == "boundary" else "5")
            elif p_type in {"long", "Long"}:
                args.append("0L" if mode == "boundary" else "10L")
            elif p_type in {"double", "Double", "float", "Float"}:
                args.append("0.0" if mode == "boundary" else "1.5")
            elif p_type in {"boolean", "Boolean"}:
                args.append("false" if mode == "boundary" else "true")
            elif p_type == "String":
                args.append('""' if mode == "boundary" else '"sample"')
            else:
                args.append("null" if mode == "boundary" else f"new {p_type}()")
        return ", ".join(args)


class GeminiClient(LLMClient):
    """Google Gemini LLMClient with structured JSON output and HTTP 429 backoff."""

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        settings = get_settings()
        self.api_key = api_key or settings.gemini_api_key
        self.model = model or settings.gemini_model

    def generate_tests(self, analysis: ClassAnalysis, sanitized_code: str) -> LlmResponse:
        prompt = (
            "Generate JUnit 5 tests covering normal, boundary, and exceptional scenarios "
            f"for Java class `{analysis.class_name}`.\n"
            f"Extracted methods: {[m.name for m in analysis.methods]}\n"
            f"Extracted branches: {[(b.method_name, b.branch_type, b.condition) for b in analysis.branches]}\n"
            "Return JSON with key `tests`: list of {method_name, scenario_type, explanation, code}.\n\n"
            f"Sanitized source:\n```java\n{sanitized_code}\n```"
        )
        raw, tokens = self._call_gemini_json(prompt)
        items = [
            LlmGeneratedTest(
                class_name=analysis.class_name,
                method_name=str(item["method_name"]),
                scenario_type=str(item.get("scenario_type", "normal")).lower(),
                explanation=str(item.get("explanation", "")),
                code=str(item["code"]),
            )
            for item in raw.get("tests", [])
        ]
        return LlmResponse(tests=items, tokens_used=tokens)

    def repair_test(
        self,
        test_item: LlmGeneratedTest,
        compiler_errors: str,
        sanitized_code: str,
    ) -> tuple[LlmGeneratedTest, int]:
        prompt = (
            f"Fix the following JUnit 5 test for `{test_item.class_name}` so it compiles.\n"
            f"Compiler errors:\n{compiler_errors}\n\n"
            f"Current test code:\n```java\n{test_item.code}\n```\n\n"
            f"Sanitized production code:\n```java\n{sanitized_code}\n```\n"
            'Return JSON: {"code": "..."}'
        )
        raw, tokens = self._call_gemini_json(prompt)
        repaired = LlmGeneratedTest(
            class_name=test_item.class_name,
            method_name=test_item.method_name,
            scenario_type=test_item.scenario_type,
            explanation=test_item.explanation,
            code=str(raw.get("code", test_item.code)),
        )
        return repaired, tokens

    def _call_gemini_json(self, prompt: str) -> tuple[dict, int]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
            f"?key={self.api_key}"
        )
        body = json.dumps(
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            }
        ).encode("utf-8")

        for attempt in range(3):
            req = urllib.request.Request(
                url,
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=45) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                usage = data.get("usageMetadata", {}).get("totalTokenCount", 500)
                return json.loads(text), int(usage)
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < 2:
                    time.sleep(2**attempt)
                    continue
                raise RuntimeError(f"Gemini API error ({exc.code})") from exc
        raise RuntimeError("Gemini API failed after retries")


def get_llm_client() -> LLMClient:
    """Return configured LLMClient (MockLLMClient in local dev or when no API key is set)."""
    settings = get_settings()
    if settings.use_mock_llm or not settings.gemini_api_key.strip():
        return MockLLMClient()
    return GeminiClient()
