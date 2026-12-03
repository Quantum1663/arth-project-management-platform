"""
Application settings.

Every value is read from environment variables (or a .env file), so the same
code runs locally, in Docker and in CI without changes. Nothing secret is
hard-coded in the source.
"""
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "ARTH Project Management API"
    ENVIRONMENT: str = "development"  # development | test | production
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "postgresql+psycopg://arth:arth@localhost:5432/arth_pm"

    # JWT settings
    JWT_SECRET_KEY: str = "dev-only-secret-key-change-me-in-production-0123456789"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    # bcrypt cost factor: each +1 doubles hashing time. Tests use a low value for speed.
    BCRYPT_ROUNDS: int = 12

    # Comma-separated list of frontend origins allowed to call the API
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    # File attachments
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_MB: int = 5
    ALLOWED_UPLOAD_EXTENSIONS: str = "pdf,png,jpg,jpeg,gif,webp,txt,md,csv,doc,docx,xls,xlsx,ppt,pptx,zip"

    # Email (leave SMTP_HOST empty to only log emails)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_TLS: bool = False
    EMAIL_FROM: str = "ARTH Projects <no-reply@arth.local>"
    APP_URL: str = "http://localhost:3000"     # used for links inside emails

    # Redis cache (leave empty to run without a cache)
    REDIS_URL: str = ""
    DASHBOARD_CACHE_SECONDS: int = 300

    # Background jobs (due-date reminders, token cleanup)
    JOBS_ENABLED: bool = True
    JOB_INTERVAL_MINUTES: int = 60

    # Where the PBAC policy file lives (relative to the backend folder)
    POLICY_FILE: str = "app/authorization/policies.yaml"

    @field_validator("DATABASE_URL")
    @classmethod
    def use_psycopg_driver(cls, v: str) -> str:
        # Hosting providers hand out "postgres://" or "postgresql://" URLs;
        # SQLAlchemy needs the driver named explicitly.
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    @property
    def allowed_extensions(self) -> set[str]:
        return {e.strip().lower() for e in self.ALLOWED_UPLOAD_EXTENSIONS.split(",") if e.strip()}

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    # lru_cache means the .env file is read once, not on every request
    return Settings()


settings = get_settings()
