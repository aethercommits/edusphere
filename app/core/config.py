from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "EduCorner"
    APP_ENV: str = "production"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    APP_BASE_URL: str = "http://localhost:5173"
    API_BASE_URL: str = "http://localhost:8000"

    # Database: PostgreSQL in production, SQLite fallback only when DATABASE_URL is not overridden
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'educorner.db').as_posix()}"

    # Security & JWT
    SECRET_KEY: str = "change-me-in-production-use-64-char-cryptographic-random-secret"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    CSRF_SECRET: str = "change-me-csrf-secret-in-production"

    # CORS & Hosts
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # Storage
    UPLOAD_DIR: str = str(BASE_DIR / "uploads")
    MAX_UPLOAD_MB: int = 25

    # Email / SMTP
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@educorner.app"
    SMTP_TLS: bool = True
    SCHOOL_EMAIL_BASE_DOMAIN: str = "educorner.app"

    # OAuth (optional; endpoints validate configuration before accepting tokens)
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    MICROSOFT_CLIENT_ID: str = ""
    MICROSOFT_CLIENT_SECRET: str = ""
    MICROSOFT_TENANT_ID: str = "common"

    # Payment Gateways
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""

    # AI (optional external LLM enhancement; built-in analytical AI works locally without external keys)
    GEMINI_API_KEY: str = ""
    OPENAI_API_KEY: str = ""

    # Bootstrap Platform Super Admin (used only on initial empty DB bootstrap)
    SUPERADMIN_EMAIL: str = "superadmin@educorner.app"
    SUPERADMIN_PASSWORD: str = ""
    SUPERADMIN_NAME: str = "Platform Super Admin"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
