"""
Centralized configuration management for CredAxis backend.
All constants, env variables, and tunable parameters live here.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings:
    # ─── Database ────────────────────────────────────────────────────────────
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://credaxis:credaxis@localhost:5432/credaxis",
    )
    DATABASE_POOL_SIZE: int = int(os.getenv("DATABASE_POOL_SIZE", "10"))
    DATABASE_MAX_OVERFLOW: int = int(os.getenv("DATABASE_MAX_OVERFLOW", "20"))

    # ─── Redis ───────────────────────────────────────────────────────────────
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    REDIS_LOCK_TIMEOUT: int = int(os.getenv("REDIS_LOCK_TIMEOUT", "60"))  # seconds

    # ─── Storage ────────────────────────────────────────────────────────────
    STORAGE_PROVIDER: str = os.getenv("STORAGE_PROVIDER", "local")
    LOCAL_STORAGE_PATH: str = os.getenv(
        "LOCAL_STORAGE_PATH", str(BASE_DIR / "storage_data")
    )

    # ─── LLM (Groq + Tavily web search) ──────────────────────────────────────
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    TAVILY_API_KEY: str = os.getenv("TAVILY_API_KEY", "")

    # ─── Risk Engine ─────────────────────────────────────────────────────────
    BASE_INTEREST_RATE: float = float(os.getenv("BASE_INTEREST_RATE", "9.0"))
    RISK_PREMIUM_MULTIPLIER: float = float(os.getenv("RISK_PREMIUM_MULTIPLIER", "6.0"))
    # Grade limit multipliers
    LIMIT_MULTIPLIER_LOW: float = float(os.getenv("LIMIT_MULTIPLIER_LOW", "1.0"))
    LIMIT_MULTIPLIER_MEDIUM: float = float(os.getenv("LIMIT_MULTIPLIER_MEDIUM", "0.8"))
    LIMIT_MULTIPLIER_HIGH: float = float(os.getenv("LIMIT_MULTIPLIER_HIGH", "0.5"))

    # ─── OCR / Extraction ────────────────────────────────────────────────────
    OCR_CONFIDENCE_THRESHOLD: float = float(
        os.getenv("OCR_CONFIDENCE_THRESHOLD", "0.75")
    )

    # ─── LLM Retry ───────────────────────────────────────────────────────────
    MAX_RETRY_LLM: int = int(os.getenv("MAX_RETRY_LLM", "2"))

    # ─── LangSmith Tracing ────────────────────────────────────────────────────
    LANGCHAIN_API_KEY: str = os.getenv("LANGCHAIN_API_KEY", "")
    LANGCHAIN_TRACING_V2: bool = os.getenv("LANGCHAIN_TRACING_V2", "false").lower() == "true"
    LANGCHAIN_PROJECT: str = os.getenv("LANGCHAIN_PROJECT", "credaxis")
    LANGCHAIN_ENDPOINT: str = os.getenv("LANGCHAIN_ENDPOINT", "https://api.smith.langchain.com")

    # ─── App ─────────────────────────────────────────────────────────────────
    APP_ENV: str = os.getenv("APP_ENV", "development")
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # ─── Defaults ────────────────────────────────────────────────────────────
    DEFAULT_REQUESTED_LIMIT: float = float(
        os.getenv("DEFAULT_REQUESTED_LIMIT", "30000000.0")
    )


settings = Settings()
