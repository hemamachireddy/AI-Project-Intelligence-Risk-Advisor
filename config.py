import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Paths
    BASE_DIR         = Path(__file__).parent
    UPLOAD_FOLDER    = BASE_DIR / "data" / "uploads"
    VECTOR_STORE_DIR = BASE_DIR / "data" / "vector_store"

    # File validation
    MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024          # 50 MB
    ALLOWED_EXTENSIONS  = {"pdf", "docx", "csv", "txt"}

    # RAG parameters
    EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    CHUNK_SIZE      = int(os.getenv("CHUNK_SIZE", "500"))
    CHUNK_OVERLAP   = int(os.getenv("CHUNK_OVERLAP", "50"))

    # Flask
    SECRET_KEY         = os.getenv("SECRET_KEY", "change-me-in-production")
    MAX_CONTENT_LENGTH = MAX_FILE_SIZE_BYTES  # Flask enforces this automatically
