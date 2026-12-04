"""Application configuration settings."""
import os
from functools import lru_cache
from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import field_validator


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    APP_NAME: str = "Student Intelligence Agent"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"

    # Database
    DATABASE_URL: str = (
        "sqlite:////tmp/student_intelligence.db"
        if os.environ.get("VERCEL")
        else "sqlite:///./student_intelligence.db"
    )

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def resolve_neon_postgres_url(cls, v: str) -> str:
        if (not v or str(v).startswith("sqlite")) and os.environ.get("VERCEL"):
            for env_key in (
                "DATABASE_URL_DATABASE_URL",
                "DATABASE_URL_POSTGRES_URL",
                "POSTGRES_URL",
            ):
                candidate = os.environ.get(env_key, "").strip()
                if candidate.startswith(("postgres://", "postgresql://")):
                    return candidate
        return v

    # API Keys
    GEMINI_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    GITHUB_TOKEN: Optional[str] = None

    # Security
    SECRET_KEY: str = "your-super-secret-key-change-in-production-min-32-chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # CORS
    FRONTEND_URL: str = "http://localhost:5173"

    @field_validator("FRONTEND_URL")
    @classmethod
    def parse_cors_origins(cls, v: str) -> List[str]:
        return [origin.strip() for origin in v.split(",")]

    # Agent Configuration
    AGENT_TIMEOUT_SECONDS: int = 120
    MAX_CONVERSATION_TURNS: int = 20
    CONFIDENCE_THRESHOLD: float = 0.7

    # File Upload
    MAX_FILE_SIZE_MB: int = 10
    ALLOWED_EXTENSIONS: str | List[str] = ["pdf"]

    @field_validator("ALLOWED_EXTENSIONS", mode="before")
    @classmethod
    def parse_allowed_extensions(cls, v):
        if isinstance(v, str):
            return [ext.strip() for ext in v.split(",") if ext.strip()]
        return v

    # Logging
    LOG_LEVEL: str = "INFO"

    # Email OTP & SMTP
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM: Optional[str] = None
    SMTP_USE_TLS: bool = True
    OTP_EXPIRE_MINUTES: int = 5
    OTP_RESEND_COOLDOWN_SECONDS: int = 45
    OTP_MAX_ATTEMPTS: int = 5

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()