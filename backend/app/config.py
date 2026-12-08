from pathlib import Path
import os
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

class Settings:
    database_url = os.getenv("DATABASE_URL", f"sqlite:///{(Path(__file__).resolve().parents[1] / 'resolveai.db').as_posix()}")
    jwt_secret_key = os.getenv("JWT_SECRET_KEY", "dev-only-resolveai-secret-change-before-deployment")
    jwt_algorithm = os.getenv("JWT_ALGORITHM", "HS256")
    access_token_expire_minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173")
    environment = os.getenv("ENVIRONMENT", "development")
    groq_api_key = os.getenv("GROQ_API_KEY", "").strip()
    groq_model = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b").strip()
    groq_timeout_seconds = float(os.getenv("GROQ_TIMEOUT_SECONDS", "20"))
    knowledge_storage_dir = Path(os.getenv("KNOWLEDGE_STORAGE_DIR", str(Path(__file__).resolve().parents[1] / "storage")))
    knowledge_upload_dir = knowledge_storage_dir / "uploads"
    chroma_persist_dir = Path(os.getenv("CHROMA_PERSIST_DIR", str(knowledge_storage_dir / "chroma")))
    embedding_model = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    embedding_device = os.getenv("EMBEDDING_DEVICE", "cpu")
    max_upload_bytes = int(os.getenv("MAX_KNOWLEDGE_UPLOAD_BYTES", str(20 * 1024 * 1024)))
    chunk_words = int(os.getenv("RAG_CHUNK_WORDS", "600"))
    chunk_overlap_words = int(os.getenv("RAG_CHUNK_OVERLAP_WORDS", "90"))
    rag_top_k = int(os.getenv("RAG_TOP_K", "5"))
    rag_min_similarity = float(os.getenv("RAG_MIN_SIMILARITY", "0.35"))
    rag_max_context_chars = int(os.getenv("RAG_MAX_CONTEXT_CHARS", "14000"))

settings = Settings()
if settings.environment == "production" and (settings.jwt_secret_key.startswith("dev-only") or len(settings.jwt_secret_key) < 32):
    raise RuntimeError("Set a strong JWT_SECRET_KEY (at least 32 characters) in production")

