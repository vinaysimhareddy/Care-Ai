"""Application Configuration Module."""
import os
from typing import List, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application Settings Schema and Environment Loader."""
    PROJECT_NAME: str = "AI Healthcare SaaS Platform"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"

    # Security / JWT
    SECRET_KEY: str = os.getenv("SECRET_KEY", "development_super_secret_jwt_key_change_in_production")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./healthcare_dev.db")

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        """Safely normalize postgres:// to postgresql:// for SQLAlchemy 2.0 while preserving SQLite/PostgreSQL."""
        if not v:
            return "sqlite:///./healthcare_dev.db"
        clean_url = v.strip()
        if clean_url.startswith("postgres://"):
            return clean_url.replace("postgres://", "postgresql://", 1)
        return clean_url

    def get_database_url(self) -> str:
        """Return clean database URL compatible with SQLAlchemy 2.0."""
        url = self.DATABASE_URL.strip() if self.DATABASE_URL else "sqlite:///./healthcare_dev.db"
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql://", 1)
        return url

    # CORS
    ALLOWED_ORIGINS: Union[List[str], str] = [
        "http://localhost:5174",
        "http://localhost:3000",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:3000",
    ]

    # AI Configuration
    AI_PROVIDER: str = os.getenv("AI_PROVIDER", "gemini")
    GEMINI_API_KEY: str = (
        os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
        or os.getenv("GOOGLE_GENAI_API_KEY")
        or ""
    )
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    AI_MODEL_NAME: str = os.getenv("AI_MODEL_NAME", "gemini-3.5-flash-lite")
    RAG_EMBEDDING_MODEL: str = "gemini-embedding-001"

    # PG-HC-RAG Feature Flags & Telemetry (additive; defaults preserve baseline RAG)
    RAG_PIPELINE_CONFIG: str = os.getenv("RAG_PIPELINE_CONFIG", "E1_baseline")
    RAG_RETRIEVAL_MODE: str = os.getenv("RAG_RETRIEVAL_MODE", "dense")
    RAG_ENABLE_CONTEXTUAL_CHUNKING: bool = os.getenv("RAG_ENABLE_CONTEXTUAL_CHUNKING", "false").lower() == "true"
    RAG_ENABLE_QUERY_NORMALIZATION: bool = os.getenv("RAG_ENABLE_QUERY_NORMALIZATION", "false").lower() == "true"
    RAG_ENABLE_PARENT_CHILD: bool = os.getenv("RAG_ENABLE_PARENT_CHILD", "false").lower() == "true"
    RAG_ENABLE_MULTI_QUERY: bool = os.getenv("RAG_ENABLE_MULTI_QUERY", "false").lower() == "true"
    RAG_ENABLE_HYDE: bool = os.getenv("RAG_ENABLE_HYDE", "false").lower() == "true"
    RAG_ENABLE_RERANKING: bool = os.getenv("RAG_ENABLE_RERANKING", "false").lower() == "true"
    RAG_ENABLE_CRAG: bool = os.getenv("RAG_ENABLE_CRAG", "false").lower() == "true"
    RAG_ENABLE_CLAIM_VERIFICATION: bool = os.getenv("RAG_ENABLE_CLAIM_VERIFICATION", "false").lower() == "true"
    ENABLE_RAG_TELEMETRY: bool = os.getenv("ENABLE_RAG_TELEMETRY", "false").lower() == "true"
    ENABLE_PG_HC_RAG: bool = os.getenv("ENABLE_PG_HC_RAG", "false").lower() == "true"

    # Predefined Development Staff Provisioning (optional; used only in development)
    DEV_LAB_TECH_EMAIL: str = os.getenv("DEV_LAB_TECH_EMAIL", "")
    DEV_LAB_TECH_PASSWORD: str = os.getenv("DEV_LAB_TECH_PASSWORD", "")
    DEV_LAB_TECH_NAME: str = os.getenv("DEV_LAB_TECH_NAME", "Laboratory Technician")
    DEV_PHARMACY_EMAIL: str = os.getenv("DEV_PHARMACY_EMAIL", "")
    DEV_PHARMACY_PASSWORD: str = os.getenv("DEV_PHARMACY_PASSWORD", "")
    DEV_PHARMACY_NAME: str = os.getenv("DEV_PHARMACY_NAME", "Pharmacy Staff")

    def get_cors_origins(self) -> List[str]:
        """Parse ALLOWED_ORIGINS into a clean list of strings."""
        if isinstance(self.ALLOWED_ORIGINS, str):
            return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]
        return self.ALLOWED_ORIGINS

    model_config = SettingsConfigDict(
        case_sensitive=True,
        env_file=(".env", "../.env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
