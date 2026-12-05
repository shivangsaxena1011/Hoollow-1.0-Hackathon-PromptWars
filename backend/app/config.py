from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "PROTOCOL ZERO"

    database_url: str = (
        "postgresql+psycopg://protocol_zero:protocol_zero_dev_password@db:5432/protocol_zero"
    )

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Normalize `postgres://` and `postgresql://` DSNs to psycopg3 format."""
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return "postgresql+psycopg://" + value[len("postgres://") :]
            if value.startswith("postgresql://"):
                return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value

    gemini_api_key: str = ""
    gemini_primary_model: str = "models/gemini-4-hydrogen"
    gemini_fallback_model: str = "models/gemini-3.8-flash"

    storage_root: Path = Path("/app/storage")
    max_file_size_mb: int = 25
    max_incident_size_mb: int = 100
    max_pdf_pages: int = 50

    cors_origins: str = "http://localhost:3000"

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    @property
    def max_incident_size_bytes(self) -> int:
        return self.max_incident_size_mb * 1024 * 1024

    @property
    def quarantine_dir(self) -> Path:
        return self.storage_root / "quarantine"

    @property
    def validated_dir(self) -> Path:
        return self.storage_root / "validated"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins and normalize Render host slugs."""
        origins: list[str] = []
        for raw in self.cors_origins.split(","):
            origin = raw.strip().rstrip("/")
            if not origin:
                continue
            if origin.startswith("http"):
                origins.append(origin)
            else:
                host = (
                    origin
                    if "." in origin or origin.startswith("localhost")
                    else f"{origin}.onrender.com"
                )
                origins.append(f"https://{host}")
        return origins

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()
