from functools import lru_cache
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "TestForge API"
    use_mock_db: bool = Field(default=True)
    dev_default_name: str = Field(default="Local Developer")
    dev_default_email: str = Field(default="y@gmail.com")
    dev_default_password: str = Field(default="Abc@1234", repr=False)
    database_url: str = Field(
        default="mysql+pymysql://testforge:testforge@localhost:3306/testforge"
    )
    jwt_secret_key: str = Field(
        default="dev-insecure-secret-change-in-production-32chars"
    )
    jwt_algorithm: str = Field(default="HS256")
    jwt_inactivity_minutes: int = Field(default=30, ge=1)
    bcrypt_cost: int = Field(default=12, ge=10, le=16)
    cors_origins: str = Field(default="http://localhost:5173")
    enforce_https: bool = Field(default=False)

    # F2: Project storage & ZIP validation limits (FR-4, NFR-3, R6)
    storage_root: str = Field(default="./storage")
    zip_max_compressed_bytes: int = Field(default=50 * 1024 * 1024, ge=1)
    zip_max_uncompressed_bytes: int = Field(default=200 * 1024 * 1024, ge=1)
    zip_max_entries: int = Field(default=5000, ge=1)
    zip_max_compression_ratio: float = Field(default=100.0, ge=1.0)

    # F3: Sandbox execution & LLM orchestrator (FR-8, NFR-6, NFR-8)
    use_mock_sandbox: bool = Field(default=True)
    docker_sandbox_image: str = Field(default="testforge/java-runner:latest")
    sandbox_memory_mb: int = Field(default=1024, ge=256)
    sandbox_cpus: str = Field(default="1.0")
    sandbox_exec_timeout_seconds: int = Field(default=30, ge=5)
    sandbox_hard_kill_seconds: int = Field(default=120, ge=10)

    use_mock_llm: bool = Field(default=True)
    gemini_api_key: str = Field(default="", repr=False)
    gemini_model: str = Field(default="gemini-2.5-flash")

    @field_validator("bcrypt_cost")
    @classmethod
    def validate_bcrypt_cost(cls, value: int) -> int:
        """Ensure bcrypt cost satisfies NFR-1 (>= 10)."""
        if value < 10:
            raise ValueError("bcrypt_cost must be at least 10 per NFR-1")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed list of allowed CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
