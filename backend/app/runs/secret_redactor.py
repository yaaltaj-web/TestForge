import re


class SecretRedactor:
    """Redacts sensitive credentials, keys, and tokens before LLM calls (NFR-15, R7)."""

    _PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
        (
            re.compile(
                r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"
            ),
            "[REDACTED_PRIVATE_KEY]",
        ),
        (re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"), "[REDACTED_API_KEY]"),
        (re.compile(r"\bsk-[A-Za-z0-9\-_]{16,}\b"), "[REDACTED_API_KEY]"),
        (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "[REDACTED_TOKEN]"),
        (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
        (
            re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b"),
            "[REDACTED_JWT]",
        ),
        (re.compile(r"(?i)Bearer\s+[A-Za-z0-9\-._~+/]+=*"), "Bearer [REDACTED_TOKEN]"),
        (
            re.compile(
                r'(?i)\b(password|passwd|pwd|secret|api_key|apikey|access_token|auth_token|private_key)\b(\s*[:=]\s*)(["\'])([^"\']+)\3'
            ),
            r'\1\2\3[REDACTED_SECRET]\3',
        ),
    )

    @classmethod
    def redact(cls, code: str) -> str:
        """Replace detected secret patterns with safe redaction placeholders."""
        sanitized = code
        for pattern, replacement in cls._PATTERNS:
            sanitized = pattern.sub(replacement, sanitized)
        return sanitized
