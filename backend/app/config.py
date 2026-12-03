from functools import lru_cache
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_ENV: str = "development"
    APP_PORT: int = 8000

    # Database: Local PostgreSQL+pgvector or Supabase Free PostgreSQL URL
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/docops"
    REDIS_URL: str = "redis://localhost:6379/0"

    # LLM Provider (Free-resource-first: 'ollama', 'groq', 'gemini', 'mock', optional 'openai')
    LLM_PROVIDER: str = "ollama"
    LLM_MODEL: str = "llama3.2"
    LLM_QUOTA_FALLBACK_PROVIDER: Optional[str] = None  # e.g., 'ollama' when free hosted quota is exhausted

    # Groq API (Fast free-tier hosted inference)
    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL: str = "openai/gpt-oss-20b"
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_TIMEOUT_SECONDS: float = 60.0

    # Support Bot governance threshold
    SUPPORT_AUTO_SEND_CONFIDENCE: int = 80

    # Ollama settings (local http://localhost:11434 needs no key; Ollama Cloud / remote may use OLLAMA_API_KEY)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_API_KEY: Optional[str] = None
    OLLAMA_TIMEOUT_SECONDS: float = 120.0

    # Free hosted Gemini tier (optional)
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # Paid OpenAI provider (optional, unused by default)
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: Optional[str] = None

    # Local Embeddings (Sentence Transformers - zero-cost, local)
    EMBEDDING_PROVIDER: str = "sentence-transformers"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    EMBEDDING_DIM: int = 384

    # Document parsing & OCR (free local tools: PyMuPDF, pdfplumber, OCRmyPDF, Tesseract)
    OCR_ENABLED: bool = True
    OCR_MIN_CHARS_PER_PAGE: int = 30
    OCR_LANGUAGE: str = "eng"

    # File Storage: 'local' (default) or 'supabase' (Supabase Storage Free)
    STORAGE_BACKEND: str = "local"
    STORAGE_LOCAL_DIR: str = "./storage"
    STORAGE_BUCKET: str = "document-operations"
    MAX_UPLOAD_SIZE_MB: int = 50  # Respects Supabase Free tier 50 MB per-file limit

    # Supabase Free (optional hosted Postgres, Storage, Auth)
    SUPABASE_URL: Optional[str] = None
    SUPABASE_ANON_KEY: Optional[str] = None
    SUPABASE_SERVICE_ROLE_KEY: Optional[str] = None  # Trusted backend operations only
    SUPABASE_JWT_SECRET: Optional[str] = None

    # Authentication: 'local' JWT (default) or 'supabase'
    AUTH_PROVIDER: str = "local"
    JWT_SECRET: str = "super-secret-docops-dev-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_MINUTES: int = 1440
    ALLOW_DEV_AUTO_AUTH: bool = True

    # Observability: structured app logs enabled; self-hosted Langfuse optional
    LOG_LEVEL: str = "INFO"
    LANGFUSE_ENABLED: bool = False
    LANGFUSE_PUBLIC_KEY: Optional[str] = None
    LANGFUSE_SECRET_KEY: Optional[str] = None
    LANGFUSE_HOST: str = "http://localhost:3001"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
