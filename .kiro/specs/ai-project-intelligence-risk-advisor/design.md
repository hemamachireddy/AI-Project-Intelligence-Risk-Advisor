# Design Document: AI Project Intelligence & Risk Advisor – Milestone 1

## Overview

The AI Project Intelligence & Risk Advisor is a Flask-based web application that lets project managers upload project documents (PDFs, DOCX, CSV, TXT), processes them through a Retrieval-Augmented Generation (RAG) pipeline, and indexes the resulting embeddings in a FAISS vector store. Milestone 1 delivers the complete document ingestion and indexing foundation along with a professional enterprise dashboard UI. Future milestones will add multi-agent AI capabilities on top of this foundation.

This document is intentionally beginner-friendly: every component is explained from first principles, with clear descriptions of *what* each piece does and *why* it exists before diving into the technical details.

---

## Architecture

The system follows a layered architecture with four distinct layers:

1. **Presentation Layer** — Vanilla HTML/CSS/JS single-page dashboard served by Flask (`templates/index.html`, `static/`)
2. **API Layer** — Flask Blueprint routes (`/api/upload`, `/api/status`) that orchestrate business logic
3. **Business Logic Layer** — Document ingestion module (`ingestion/`) and RAG pipeline module (`rag/`)
4. **Storage Layer** — Local filesystem for uploaded files (`data/uploads/`) and FAISS vector index (`data/vector_store/`)

```mermaid
graph TD
    Browser["Browser\n(Dashboard UI)"] -->|HTTP POST /api/upload| Flask["Flask Application\n(app.py)"]
    Browser -->|HTTP GET /api/status| Flask
    Flask --> Ingestion["Document Ingestion Module\n(ingestion/)"]
    Flask --> RAG["RAG Pipeline\n(rag/)"]
    Ingestion --> FS1["data/uploads/\n(saved files)"]
    RAG --> FS2["data/vector_store/\n(FAISS index + metadata)"]
    Ingestion -->|DocumentRecord| RAG
```

See Section 1 for the full folder structure and Section 6 for the end-to-end data flow diagram.

---

## Components and Interfaces

The system comprises the following major components. Each is described in detail in later sections.

| Component | Location | Responsibility |
|-----------|----------|---------------|
| **Validators** | `ingestion/validators.py` | Extension and size checks before any file I/O |
| **Loaders** | `ingestion/pdf_loader.py`, `docx_loader.py`, `csv_loader.py`, `txt_loader.py` | Format-specific text extraction |
| **DocumentProcessor** | `ingestion/document_processor.py` | Orchestrates validation + loader dispatch, builds `DocumentRecord` |
| **Chunker** | `rag/chunking.py` | Splits extracted text into overlapping `Chunk` objects |
| **EmbeddingGenerator** | `rag/embeddings.py` | Converts `Chunk` lists to `Embedding` vectors via Sentence Transformers |
| **VectorStore** | `rag/vector_store.py` | FAISS index management: add, save, load |
| **Pipeline** | `pipeline/ingest_pipeline.py` | Chains all components end-to-end for a single upload request |
| **Flask Routes** | `routes/api.py`, `routes/ui.py` | HTTP entry points; request parsing and response formatting |
| **Dashboard** | `templates/index.html`, `static/` | Single-page UI with live metrics and upload form |

Each loader exposes the same interface:
```python
def extract_text(file_path: Path) -> str:
    """Returns extracted text or raises an exception on failure."""
```

See Sections 4 and 5 for full class and function designs.

---

## Data Models

See Section 3 for the full Python `TypedDict` definitions. Summary:

| Model | Key Fields | Description |
|-------|-----------|-------------|
| `DocumentRecord` | `document_id`, `original_filename`, `file_type`, `extracted_text`, `upload_timestamp`, `processing_status`, `error_message` | Output of ingestion for one file |
| `Chunk` | `document_id`, `source_file`, `chunk_index`, `text` | One overlapping text segment |
| `Embedding` | `document_id`, `source_file`, `chunk_index`, `chunk_text`, `vector` | Vector + metadata for FAISS storage |

---

## Error Handling

See Section 9 for the full error handling strategy. Summary of the layered approach:

- **Loaders** raise exceptions freely; they do not swallow errors
- **`document_processor.py`** catches all loader exceptions, sets `DocumentRecord.processing_status = "failed"`, and records the error message — the application never crashes
- **`ingest_pipeline.py`** processes each file independently; a failed file does not prevent processing of others
- **Flask route handler** returns HTTP 200 with per-file status objects; only returns HTTP 400 when no files are provided at all
- **JavaScript frontend** displays inline error messages without page navigation

---

## Testing Strategy

See Section 10 for the complete testing plan. Summary:

- **Framework**: `pytest` with `hypothesis` for property-based tests
- **`tests/test_document_ingestion.py`**: Covers all four format loaders, invalid extension rejection, empty document handling, size limits, and duplicate filename collision
- **`tests/test_rag_pipeline.py`**: Covers chunking, embedding, vector store indexing, and round-trip persistence
- **Property tests**: Four universally-quantified properties (no-empty-chunk, embedding count invariant, dimension consistency, persistence round-trip)

---

## 1. Folder and Module Structure

```
ai-project-advisor/           ← project root
│
├── app.py                    ← Flask application entry point; registers all routes
├── config.py                 ← Centralised configuration (paths, model names, limits)
├── requirements.txt          ← Python dependencies
├── .env                      ← Environment variables (never commit secrets here)
├── ARCHITECTURE.md           ← Architecture documentation (Requirement 10)
│
├── ingestion/                ← Document Ingestion Module (Requirement 1-3)
│   ├── __init__.py
│   ├── validators.py         ← File extension and size validation
│   ├── pdf_loader.py         ← PDF text extraction via PyPDF
│   ├── docx_loader.py        ← DOCX text extraction via python-docx
│   ├── csv_loader.py         ← CSV text extraction via Pandas
│   ├── txt_loader.py         ← TXT text extraction (UTF-8)
│   └── document_processor.py ← Orchestrates validation + loader dispatch
│
├── rag/                      ← RAG Pipeline Module (Requirements 4-6)
│   ├── __init__.py
│   ├── chunking.py           ← Text chunking with configurable size + overlap
│   ├── embeddings.py         ← Sentence Transformer embedding generation
│   └── vector_store.py       ← FAISS index creation, insertion, persist, load
│
├── pipeline/                 ← End-to-end pipeline orchestration (Requirement 7)
│   ├── __init__.py
│   └── ingest_pipeline.py    ← Chains ingestion → chunking → embedding → indexing
│
├── agents/                   ← Future agent designs (Requirement 10)
│   └── agent_design.md
│
├── data/                     ← Runtime data (git-ignored)
│   ├── uploads/              ← Saved uploaded files
│   └── vector_store/         ← Persisted FAISS index + metadata
│
├── static/                   ← Frontend assets
│   ├── css/
│   │   └── dashboard.css
│   ├── js/
│   │   └── dashboard.js
│   └── icons/                ← SVG icons for sidebar
│
├── templates/
│   └── index.html            ← Single-page dashboard HTML
│
└── tests/                    ← Automated tests (Requirement 11)
    ├── __init__.py
    ├── conftest.py           ← Shared pytest fixtures
    ├── test_document_ingestion.py
    └── test_rag_pipeline.py
```

**Why this structure?**
Each top-level folder maps to one concern (ingestion, RAG, pipeline, frontend). This separation means you can change how PDFs are loaded without touching the vector store code, and you can swap FAISS for another vector DB without touching the ingestion code.

---

## 2. Flask Application Design

### 2.1 Application Factory (`app.py`)

`app.py` creates and configures the Flask app. It is intentionally thin — business logic lives in the modules, not here.

```python
# app.py (simplified)
from flask import Flask
from config import Config

def create_app(config_object=Config):
    app = Flask(__name__)
    app.config.from_object(config_object)

    # Ensure runtime directories exist on startup (Requirement 9.4)
    from pipeline.ingest_pipeline import ensure_directories
    ensure_directories(app.config)

    # Register route blueprints
    from routes.api import api_bp
    from routes.ui  import ui_bp
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(ui_bp)

    return app

if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
```

> **Blueprint pattern**: Routes are split into two Blueprints. `ui_bp` serves the HTML page. `api_bp` serves JSON endpoints consumed by the JavaScript frontend. This keeps UI-serving code separate from API code.

### 2.2 Configuration (`config.py`)

```python
# config.py
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Paths
    BASE_DIR        = Path(__file__).parent
    UPLOAD_FOLDER   = BASE_DIR / "data" / "uploads"
    VECTOR_STORE_DIR= BASE_DIR / "data" / "vector_store"

    # File validation
    MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024          # 50 MB
    ALLOWED_EXTENSIONS  = {"pdf", "docx", "csv", "txt"}

    # RAG parameters
    EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    CHUNK_SIZE      = int(os.getenv("CHUNK_SIZE", 500))
    CHUNK_OVERLAP   = int(os.getenv("CHUNK_OVERLAP", 50))

    # Flask
    SECRET_KEY      = os.getenv("SECRET_KEY", "change-me-in-production")
    MAX_CONTENT_LENGTH = MAX_FILE_SIZE_BYTES  # Flask enforces this automatically
```

> All tuneable values live here. `.env` overrides are supported so you can adjust chunk size without editing code.

### 2.3 Routes

#### UI Blueprint (`routes/ui.py`)

```python
from flask import Blueprint, render_template

ui_bp = Blueprint("ui", __name__)

@ui_bp.route("/")
def index():
    """Serve the single-page dashboard."""
    return render_template("index.html")
```

#### API Blueprint (`routes/api.py`)

| Method | URL | Description |
|--------|-----|-------------|
| `POST` | `/api/upload` | Accept one or more files, run full pipeline |
| `GET`  | `/api/status` | Return dashboard overview metrics |

---

#### `POST /api/upload`

**Request** — `multipart/form-data`

| Field | Type | Description |
|-------|------|-------------|
| `files` | File[] | One or more files attached under the key `files` |

**Success Response** — `200 OK`

```json
{
  "results": [
    {
      "document_id": "a1b2c3d4",
      "filename": "project_proposal.pdf",
      "status": "completed",
      "chunk_count": 42,
      "vector_count": 42
    },
    {
      "document_id": "e5f6g7h8",
      "filename": "meeting_notes.docx",
      "status": "completed",
      "chunk_count": 15,
      "vector_count": 15
    }
  ]
}
```

**Partial Failure Response** — `200 OK` (individual errors do not change HTTP status; Requirement 7.4)

```json
{
  "results": [
    {
      "document_id": null,
      "filename": "bad_file.exe",
      "status": "failed",
      "error": "Unsupported file extension: .exe"
    },
    {
      "document_id": "a1b2c3d4",
      "filename": "valid_doc.pdf",
      "status": "completed",
      "chunk_count": 20,
      "vector_count": 20
    }
  ]
}
```

**Error Response** — `400 Bad Request` (no files provided)

```json
{
  "error": "No files provided in the request."
}
```

---

#### `GET /api/status`

**Response** — `200 OK`

```json
{
  "total_documents": 5,
  "supported_formats": ["pdf", "docx", "csv", "txt"],
  "documents": [
    {
      "document_id": "a1b2c3d4",
      "filename": "project_proposal.pdf",
      "file_type": "pdf",
      "status": "completed",
      "upload_timestamp": "2025-01-15T10:30:00Z",
      "chunk_count": 42
    }
  ],
  "total_chunks": 120,
  "total_vectors": 120,
  "vector_store_initialized": true
}
```

> This endpoint is called by the dashboard JavaScript on page load and after every successful upload to keep metrics live (Requirement 8.5-8.6).

---

## 3. Data Models

Python `TypedDict` classes give you dictionary-style access with type hints — beginner-friendly because they work like normal Python dicts but document their expected shape.

```python
# models.py
from typing import TypedDict, Optional, List
from datetime import datetime

class DocumentRecord(TypedDict):
    """
    The structured output of the ingestion module for one file.
    Every downstream component (chunker, embedder) reads from this.
    """
    document_id:       str           # Unique ID generated at upload time (UUID4 short)
    original_filename: str           # Filename as the user named it (never sanitised away)
    sanitised_filename:str           # Werkzeug secure_filename() result saved to disk
    file_type:         str           # "pdf" | "docx" | "csv" | "txt"
    extracted_text:    str           # Full text extracted from the document
    upload_timestamp:  str           # ISO 8601 string, e.g. "2025-01-15T10:30:00Z"
    processing_status: str           # "pending" | "completed" | "failed"
    error_message:     Optional[str] # Populated only when status == "failed"


class Chunk(TypedDict):
    """
    A single text segment produced by the Chunker.
    Carries enough metadata to trace it back to its source document.
    """
    document_id:  str   # Links back to DocumentRecord.document_id
    source_file:  str   # DocumentRecord.original_filename for human readability
    chunk_index:  int   # 0-based position within the document
    text:         str   # The actual text content of this chunk


class Embedding(TypedDict):
    """
    A numerical vector representation of one Chunk.
    The vector field is a plain Python list so it is JSON-serialisable.
    """
    document_id: str        # Inherited from the source Chunk
    source_file: str        # Inherited from the source Chunk
    chunk_index: int        # Inherited from the source Chunk
    chunk_text:  str        # The original text (kept for display/debugging)
    vector:      List[float]# 384-dimensional vector from all-MiniLM-L6-v2
```

> **Why keep `chunk_text` in `Embedding`?**
> When a future query retrieves a vector from FAISS, you need the original text to show the user. Storing it alongside the vector avoids a second lookup.

---

## 4. Document Ingestion Module Design

### 4.1 validators.py

```python
# ingestion/validators.py
from pathlib import Path

ALLOWED_EXTENSIONS = {"pdf", "docx", "csv", "txt"}
MAX_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB

def validate_extension(filename: str) -> tuple[bool, str]:
    """
    Returns (True, "") if extension is allowed,
    or (False, error_message) if not.
    """
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"Unsupported file extension '.{ext}' in '{filename}'. Accepted: pdf, docx, csv, txt."
    return True, ""

def validate_size(file_size_bytes: int, filename: str) -> tuple[bool, str]:
    """
    Returns (True, "") if within limit,
    or (False, error_message) if too large.
    """
    if file_size_bytes > MAX_SIZE_BYTES:
        mb = file_size_bytes / (1024 * 1024)
        return False, f"File '{filename}' is {mb:.1f} MB, which exceeds the 50 MB limit."
    return True, ""
```

### 4.2 Loader Interfaces

Each loader follows the same simple contract: receive a file path, return extracted text as a string. If anything goes wrong, raise an exception — the `document_processor.py` orchestrator catches it.

#### `pdf_loader.py`

```python
# ingestion/pdf_loader.py
from pathlib import Path
import pypdf

def extract_text(file_path: Path) -> str:
    """
    Opens a PDF and concatenates text from every page.
    Returns the full text as a single string.
    """
    reader = pypdf.PdfReader(str(file_path))
    pages = []
    for page in reader.pages:
        page_text = page.extract_text() or ""
        pages.append(page_text)
    return "\n".join(pages)
```

#### `docx_loader.py`

```python
# ingestion/docx_loader.py
from pathlib import Path
import docx

def extract_text(file_path: Path) -> str:
    """
    Opens a DOCX and joins all paragraph texts with newlines.
    """
    doc = docx.Document(str(file_path))
    paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
    return "\n".join(paragraphs)
```

#### `csv_loader.py`

```python
# ingestion/csv_loader.py
from pathlib import Path
import pandas as pd

def extract_text(file_path: Path) -> str:
    """
    Reads a CSV into a DataFrame and converts each row to a readable string.
    Example row: "col1=val1 | col2=val2 | col3=val3"
    """
    df = pd.read_csv(file_path)
    rows = []
    for _, row in df.iterrows():
        row_str = " | ".join(f"{col}={val}" for col, val in row.items())
        rows.append(row_str)
    return "\n".join(rows)
```

#### `txt_loader.py`

```python
# ingestion/txt_loader.py
from pathlib import Path

def extract_text(file_path: Path) -> str:
    """
    Reads a plain text file using UTF-8 encoding.
    """
    return file_path.read_text(encoding="utf-8")
```

### 4.3 `document_processor.py` — Orchestrator

This is the main entry point for the ingestion module. It ties together validation, file saving, loader dispatch, and `DocumentRecord` construction.

```python
# ingestion/document_processor.py
import uuid
from datetime import datetime, timezone
from pathlib import Path
from werkzeug.utils import secure_filename
from werkzeug.datastructures import FileStorage

from .validators import validate_extension, validate_size
from . import pdf_loader, docx_loader, csv_loader, txt_loader
from models import DocumentRecord

LOADER_MAP = {
    "pdf":  pdf_loader.extract_text,
    "docx": docx_loader.extract_text,
    "csv":  csv_loader.extract_text,
    "txt":  txt_loader.extract_text,
}

def process_file(file: FileStorage, upload_folder: Path) -> DocumentRecord:
    """
    Full ingestion for one file:
      1. Validate extension and size
      2. Sanitise filename and save to disk (avoid overwrites)
      3. Dispatch to the correct loader
      4. Build and return a DocumentRecord
    """
    original_name = file.filename or "unknown"
    timestamp     = datetime.now(timezone.utc).isoformat()
    doc_id        = uuid.uuid4().hex[:8]  # Short, human-readable unique ID

    # --- Step 1: Validate ---
    ok, err = validate_extension(original_name)
    if not ok:
        return _failed_record(doc_id, original_name, timestamp, err)

    file_bytes = file.read()
    file.seek(0)  # Reset so we can save it again below

    ok, err = validate_size(len(file_bytes), original_name)
    if not ok:
        return _failed_record(doc_id, original_name, timestamp, err)

    # --- Step 2: Save ---
    ext            = Path(original_name).suffix.lower().lstrip(".")
    safe_name      = secure_filename(original_name)
    save_path      = _unique_path(upload_folder, safe_name)
    save_path.write_bytes(file_bytes)

    # --- Step 3: Extract text ---
    record: DocumentRecord = {
        "document_id":        doc_id,
        "original_filename":  original_name,
        "sanitised_filename": save_path.name,
        "file_type":          ext,
        "extracted_text":     "",
        "upload_timestamp":   timestamp,
        "processing_status":  "pending",
        "error_message":      None,
    }

    try:
        loader = LOADER_MAP[ext]
        text   = loader(save_path)
        if not text or not text.strip():
            record["processing_status"] = "failed"
            record["error_message"]     = f"Document '{original_name}' yielded no extractable text."
        else:
            record["extracted_text"]    = text
            record["processing_status"] = "completed"
    except Exception as exc:
        record["processing_status"] = "failed"
        record["error_message"]     = f"Extraction failed for '{original_name}': {exc}"

    return record


def _failed_record(doc_id, filename, timestamp, error) -> DocumentRecord:
    return {
        "document_id":        doc_id,
        "original_filename":  filename,
        "sanitised_filename": "",
        "file_type":          "",
        "extracted_text":     "",
        "upload_timestamp":   timestamp,
        "processing_status":  "failed",
        "error_message":      error,
    }


def _unique_path(folder: Path, filename: str) -> Path:
    """
    If 'report.pdf' already exists, return 'report_1.pdf', then 'report_2.pdf', etc.
    Prevents overwriting existing files (Requirement 1.5).
    """
    target = folder / filename
    if not target.exists():
        return target
    stem   = Path(filename).stem
    suffix = Path(filename).suffix
    counter = 1
    while True:
        candidate = folder / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1
```

---

## 5. RAG Pipeline Module Design

### 5.1 `chunking.py`

**What is chunking?**
Large documents can't be fed into an embedding model whole — they're too long and lose context at the edges. We split the text into smaller overlapping windows (chunks). The overlap ensures that a sentence split across a chunk boundary isn't lost.

```
Text: "The project scope covers three phases. Phase 1 begins in January..."
      ├── Chunk 0: "The project scope covers three phases. Phase 1 begins"   (500 chars)
      └── Chunk 1: "Phase 1 begins in January..."                            (500 chars, 50-char overlap)
```

```python
# rag/chunking.py
from typing import List
from models import DocumentRecord, Chunk

def chunk_document(
    record: DocumentRecord,
    chunk_size: int = 500,
    chunk_overlap: int = 50,
) -> List[Chunk]:
    """
    Splits the extracted_text in a DocumentRecord into overlapping Chunks.

    Algorithm:
      - Start at position 0
      - Take chunk_size characters → that is one Chunk
      - Advance by (chunk_size - chunk_overlap) characters for the next Chunk
      - Stop when we reach the end of the text
      - Skip any chunk that is entirely whitespace
    """
    text = record.get("extracted_text", "")
    if not text or not text.strip():
        return []

    doc_id      = record["document_id"]
    source_file = record["original_filename"]
    step        = chunk_size - chunk_overlap  # How far we advance each iteration
    chunks: List[Chunk] = []
    index = 0
    pos   = 0

    while pos < len(text):
        segment = text[pos : pos + chunk_size]
        if segment.strip():          # Skip whitespace-only segments
            chunks.append({
                "document_id": doc_id,
                "source_file": source_file,
                "chunk_index": index,
                "text":        segment,
            })
            index += 1
        pos += step

    return chunks
```

> **Coverage guarantee (Requirement 4.7):** Every character in the original text is covered by at least one chunk because `pos` advances by `step < chunk_size`. No content is silently dropped.

### 5.2 `embeddings.py`

**What is an embedding?**
An embedding converts a piece of text into a list of 384 numbers (for `all-MiniLM-L6-v2`). Texts with similar meaning produce number lists that are "close" to each other in 384-dimensional space. FAISS uses this closeness to find relevant documents.

```python
# rag/embeddings.py
import logging
from typing import List
from sentence_transformers import SentenceTransformer
from models import Chunk, Embedding

logger = logging.getLogger(__name__)

class EmbeddingGenerator:
    """
    Wraps a Sentence Transformers model.
    Instantiate once and reuse — loading the model is expensive.
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        logger.info("Loading embedding model: %s", model_name)
        self._model = SentenceTransformer(model_name)
        self.dimension = self._model.get_sentence_embedding_dimension()

    def generate(self, chunks: List[Chunk]) -> List[Embedding]:
        """
        Converts a list of Chunks into Embeddings.
        Returns an empty list when given an empty list (Requirement 5.4).
        Raises ValueError if model encoding fails (Requirement 5.5).
        """
        if not chunks:
            return []

        texts = [chunk["text"] for chunk in chunks]
        try:
            vectors = self._model.encode(texts, convert_to_numpy=True)
        except Exception as exc:
            msg = f"Embedding generation failed for batch of {len(chunks)} chunks: {exc}"
            logger.error(msg)
            raise ValueError(msg) from exc

        embeddings: List[Embedding] = []
        for chunk, vector in zip(chunks, vectors):
            embeddings.append({
                "document_id": chunk["document_id"],
                "source_file": chunk["source_file"],
                "chunk_index": chunk["chunk_index"],
                "chunk_text":  chunk["text"],
                "vector":      vector.tolist(),
            })
        return embeddings
```

> `convert_to_numpy=True` returns a 2-D NumPy array — one row per chunk. We iterate over rows and pair each with the original Chunk to build `Embedding` dicts.

### 5.3 `vector_store.py`

**What is FAISS?**
FAISS (Facebook AI Similarity Search) is a library for fast nearest-neighbour search over large collections of vectors. Think of it as a specialised database for numbers lists. We store one vector per chunk, then later a query vector finds the most similar stored vectors in milliseconds.

```python
# rag/vector_store.py
import json
import logging
import numpy as np
import faiss
from pathlib import Path
from typing import List, Dict, Any

from models import Embedding

logger = logging.getLogger(__name__)

INDEX_FILE    = "faiss.index"
METADATA_FILE = "metadata.json"

class VectorStore:
    """
    Wraps a FAISS flat (brute-force) index.

    Flat index = exact search (no approximation). Appropriate for
    Milestone 1 where document counts are small. Can be swapped for
    an IVF or HNSW index later without changing the interface.

    Internal state:
      _index    : faiss.IndexFlatL2 — the FAISS index object
      _metadata : List[dict]        — one entry per vector, same order as FAISS IDs
    """

    def __init__(self, store_dir: Path, dimension: int):
        self._store_dir = store_dir
        self._dimension = dimension
        self._metadata: List[Dict[str, Any]] = []

        index_path = store_dir / INDEX_FILE
        meta_path  = store_dir / METADATA_FILE

        if index_path.exists() and meta_path.exists():
            logger.info("Loading existing FAISS index from %s", store_dir)
            self._index = faiss.read_index(str(index_path))
            with open(meta_path, "r", encoding="utf-8") as f:
                self._metadata = json.load(f)
        else:
            logger.info("Creating new FAISS flat L2 index (dim=%d)", dimension)
            self._index = faiss.IndexFlatL2(dimension)

    def add(self, embeddings: List[Embedding]) -> None:
        """
        Inserts embeddings into the FAISS index and appends their
        metadata to the internal list. Order is preserved.
        Does nothing on empty input (Requirement 6.5).
        """
        if not embeddings:
            return

        vectors = np.array(
            [emb["vector"] for emb in embeddings],
            dtype=np.float32
        )
        try:
            self._index.add(vectors)
        except Exception as exc:
            msg = f"FAISS add failed: {exc}"
            logger.error(msg)
            raise RuntimeError(msg) from exc

        for emb in embeddings:
            self._metadata.append({
                "document_id": emb["document_id"],
                "source_file": emb["source_file"],
                "chunk_index": emb["chunk_index"],
                "chunk_text":  emb["chunk_text"],
            })

    def save(self) -> None:
        """
        Persists the FAISS index and metadata JSON to disk.
        Writes metadata to a temp file first to avoid corruption on failure.
        """
        self._store_dir.mkdir(parents=True, exist_ok=True)
        index_path = self._store_dir / INDEX_FILE
        meta_path  = self._store_dir / METADATA_FILE
        tmp_meta   = self._store_dir / "metadata.tmp.json"

        try:
            faiss.write_index(self._index, str(index_path))
            with open(tmp_meta, "w", encoding="utf-8") as f:
                json.dump(self._metadata, f, indent=2)
            tmp_meta.replace(meta_path)   # Atomic rename — avoids partial writes
        except Exception as exc:
            msg = f"VectorStore save failed: {exc}"
            logger.error(msg)
            raise RuntimeError(msg) from exc

    @property
    def vector_count(self) -> int:
        return self._index.ntotal
```

---

## 6. End-to-End Data Flow Diagram

```mermaid
sequenceDiagram
    actor PM as Project Manager
    participant UI as Dashboard (HTML/JS)
    participant API as Flask API (/api/upload)
    participant DP as document_processor.py
    participant Loader as Loader (pdf/docx/csv/txt)
    participant CK as chunking.py
    participant EG as embeddings.py
    participant VS as vector_store.py
    participant FS as Filesystem (data/)

    PM->>UI: Select files and click Upload
    UI->>API: POST /api/upload (multipart/form-data)
    
    loop For each file
        API->>DP: process_file(file, upload_folder)
        DP->>DP: validate_extension(), validate_size()
        alt Validation fails
            DP-->>API: DocumentRecord{status: "failed"}
        else Validation passes
            DP->>FS: Save sanitised file to data/uploads/
            DP->>Loader: extract_text(file_path)
            Loader-->>DP: extracted_text: str
            DP-->>API: DocumentRecord{status: "completed", extracted_text}
        end
        
        API->>CK: chunk_document(record)
        CK-->>API: List[Chunk]
        
        API->>EG: generator.generate(chunks)
        EG-->>API: List[Embedding]
        
        API->>VS: store.add(embeddings)
        VS->>FS: (in-memory FAISS update)
        API->>VS: store.save()
        VS->>FS: Write faiss.index + metadata.json
    end
    
    API-->>UI: JSON results array
    UI->>API: GET /api/status
    API-->>UI: JSON metrics
    UI->>PM: Refresh dashboard metrics
```

```mermaid
graph TD
    A[Uploaded File] --> B{Validate Extension & Size}
    B -- Invalid --> C[Return Error Response]
    B -- Valid --> D[Save to data/uploads/]
    D --> E[Extract Text\npdf/docx/csv/txt loader]
    E -- Empty/Error --> F[DocumentRecord status=failed]
    E -- Success --> G[DocumentRecord status=completed]
    G --> H[chunk_document\n500 chars, 50 overlap]
    H --> I[EmbeddingGenerator.generate\nall-MiniLM-L6-v2 → 384-dim vectors]
    I --> J[VectorStore.add\nFAISS IndexFlatL2]
    J --> K[VectorStore.save\ndata/vector_store/faiss.index\ndata/vector_store/metadata.json]
    K --> L[Return: doc_id, chunk_count, vector_count]
```

---

## 7. FAISS Index Structure and Metadata Mapping

### 7.1 Why Two Files?

FAISS only stores raw floating-point vectors — it has no concept of "which document does vector #42 belong to?" We solve this with a parallel metadata list stored as JSON.

```
FAISS Index (faiss.index)        Metadata List (metadata.json)
─────────────────────────        ──────────────────────────────
ID 0 → [0.12, -0.45, ...]   ←→  index 0 → {"document_id": "a1b2c3d4",
ID 1 → [0.33,  0.21, ...]   ←→  index 1 →  "source_file": "proposal.pdf",
ID 2 → [0.08, -0.11, ...]   ←→  index 2 →  "chunk_index": 0,
...                              ...          "chunk_text": "The project ..."}
```

**The critical invariant:** The position of a vector in FAISS always equals the position of its metadata entry in the JSON list. FAISS auto-assigns sequential integer IDs (0, 1, 2 …) so we never need to manage IDs manually.

### 7.2 FAISS Index Type: `IndexFlatL2`

- **Flat** means no approximation — FAISS checks every vector on every search. This is accurate but O(n).
- **L2** means Euclidean distance (smaller = more similar). For Sentence Transformers, cosine similarity and L2 give equivalent rankings when vectors are normalised.
- For Milestone 1 with small document sets (< 100k chunks), flat search is fast enough. Future milestones can switch to `IndexIVFFlat` for scalability.

### 7.3 `metadata.json` Schema

```json
[
  {
    "document_id": "a1b2c3d4",
    "source_file": "project_proposal.pdf",
    "chunk_index": 0,
    "chunk_text":  "The project scope covers three phases of delivery..."
  },
  {
    "document_id": "a1b2c3d4",
    "source_file": "project_proposal.pdf",
    "chunk_index": 1,
    "chunk_text":  "phases of delivery. Phase 1 begins in January..."
  }
]
```

### 7.4 Round-Trip Persistence

On save:
1. `faiss.write_index(index, path)` → serialises the binary index
2. `json.dump(metadata, path)` → serialises the metadata list (via atomic temp-file rename)

On load:
1. `faiss.read_index(path)` → restores exact binary state; `index.ntotal` equals the original count
2. `json.load(path)` → restores metadata list; `len(metadata)` equals `index.ntotal`

This guarantees the round-trip persistence property (Requirement 6.7, 11.6).

---

## 8. Static Frontend Design

### 8.1 Layout Overview

The dashboard is a single HTML page (`templates/index.html`) with no server-side templating — all dynamic data comes via `fetch()` calls to the JSON API.

```
┌──────────────────────────────────────────────────────────────┐
│  🤖  AI Project Advisor                       [nav logo]      │
├─────────────────┬────────────────────────────────────────────┤
│  SIDEBAR NAV    │  MAIN CONTENT AREA                         │
│  (dark navy)    │  (white / light grey)                      │
│                 │                                            │
│  ▶ Dashboard    │  [Active section renders here]             │
│    Overview     │                                            │
│                 │                                            │
│    Document     │                                            │
│    Upload       │                                            │
│                 │                                            │
│    Project      │                                            │
│    Scope        │                                            │
│                 │                                            │
│    Risk         │                                            │
│    Analysis     │                                            │
│                 │                                            │
│    Blocker      │                                            │
│    Tracking     │                                            │
│                 │                                            │
│    AI           │                                            │
│    Assistant    │                                            │
└─────────────────┴────────────────────────────────────────────┘
```

### 8.2 Colour Palette and Typography

| Token | Value | Usage |
|-------|-------|-------|
| `--navy`      | `#0d1b2a` | Sidebar background |
| `--navy-light`| `#1b2d42` | Sidebar hover state |
| `--accent`    | `#2563eb` | Buttons, active nav, progress bars |
| `--accent-hover`| `#1d4ed8` | Button hover |
| `--surface`   | `#f8fafc` | Main content background |
| `--card`      | `#ffffff` | Metric card backgrounds |
| `--text-dark` | `#1e293b` | Body text |
| `--text-muted`| `#64748b` | Labels, timestamps |
| `--success`   | `#16a34a` | "completed" status badge |
| `--error`     | `#dc2626` | "failed" status badge |
| `--pending`   | `#d97706` | "pending" status badge |

Font: `Inter` (Google Fonts) — clean, professional, legible at all sizes.

### 8.3 Dashboard Overview Section

Displays four metric cards (Requirement 8.5) populated by `GET /api/status`:

```
┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐
│  📄 Documents    │  │  🧩 Chunks       │  │  🔢 Vectors      │  │  📂 Formats      │
│                  │  │                  │  │                  │  │                  │
│      5           │  │     120          │  │     120          │  │  PDF DOCX        │
│   uploaded       │  │   extracted      │  │   indexed        │  │  CSV  TXT        │
└──────────────────┘  └──────────────────┘  └──────────────────┘  └──────────────────┘

Document Processing Status
┌───────────────────────────────────────────────────────────┐
│ Filename              │ Type │ Status    │ Uploaded        │
├───────────────────────────────────────────────────────────┤
│ project_proposal.pdf  │ PDF  │ ✅ done  │ 2025-01-15 10:30│
│ meeting_notes.docx    │ DOCX │ ✅ done  │ 2025-01-15 10:31│
│ bad_data.xlsx         │ XLSX │ ❌ failed│ 2025-01-15 10:32│
└───────────────────────────────────────────────────────────┘
```

### 8.4 Document Upload Section

```
┌──────────────────────────────────────────────────────┐
│  Upload Documents                                    │
│                                                      │
│  ┌────────────────────────────────────────────────┐ │
│  │                                                │ │
│  │   📁  Drag and drop files here                 │ │
│  │       or click to browse                       │ │
│  │                                                │ │
│  │   Accepted: PDF, DOCX, CSV, TXT  Max: 50 MB   │ │
│  └────────────────────────────────────────────────┘ │
│                                                      │
│  Selected files:                                     │
│  • project_proposal.pdf  (1.2 MB)                   │
│  • meeting_notes.docx    (0.3 MB)                   │
│                                                      │
│  [  Upload Documents  ]  ← blue button              │
│                                                      │
│  ── Upload Results ──────────────────────────────── │
│  ✅ project_proposal.pdf  →  42 chunks, 42 vectors  │
│  ✅ meeting_notes.docx    →  15 chunks, 15 vectors  │
└──────────────────────────────────────────────────────┘
```

### 8.5 Placeholder Sections

For Project Scope, Risk Analysis, Blocker Tracking, and AI Assistant (Requirement 8.8):

```
┌──────────────────────────────────────────────────────┐
│                                                      │
│          🚧  Coming in a Future Milestone            │
│                                                      │
│   Risk Analysis will automatically detect risks,    │
│   dependencies, and blockers from your documents    │
│   using AI agents.                                   │
│                                                      │
│          [ Learn More About Our Roadmap ]            │
│                                                      │
└──────────────────────────────────────────────────────┘
```

### 8.6 `dashboard.js` — Key Functions

```javascript
// static/js/dashboard.js

// --- Navigation ---
function showSection(sectionId) {
    // Hide all sections, show the target, mark nav link active
}

// --- Metrics ---
async function loadStatus() {
    const data = await fetch("/api/status").then(r => r.json());
    document.getElementById("doc-count").textContent   = data.total_documents;
    document.getElementById("chunk-count").textContent = data.total_chunks;
    document.getElementById("vector-count").textContent= data.total_vectors;
    renderDocumentTable(data.documents);
}

// --- Upload ---
async function uploadFiles(files) {
    const formData = new FormData();
    for (const file of files) formData.append("files", file);

    showUploadSpinner();
    const response = await fetch("/api/upload", { method: "POST", body: formData });
    const data     = await response.json();

    renderUploadResults(data.results);  // Show per-file success/error
    await loadStatus();                 // Refresh overview metrics
}

// --- On page load ---
document.addEventListener("DOMContentLoaded", () => {
    loadStatus();
    showSection("dashboard-overview");
});
```

### 8.7 Responsive Layout Strategy

- Sidebar: fixed width `240px` on desktop, collapses to hidden + hamburger button on `< 768px`
- Metric cards: CSS Grid with `repeat(auto-fit, minmax(200px, 1fr))` — flow from 4-across to 1-across
- Document table: horizontal scroll wrapper on narrow viewports
- Min supported width: `320px` (Requirement 8.4)

---

## 9. Error Handling Strategy

### 9.1 Layered Error Containment

```
Layer 1: Loaders (pdf_loader, docx_loader, etc.)
  → Raise exceptions freely; do not swallow errors
  
Layer 2: document_processor.py
  → Catches all exceptions from loaders
  → Sets DocumentRecord.processing_status = "failed"
  → Records error_message in DocumentRecord
  → Never crashes the application
  
Layer 3: ingest_pipeline.py
  → Processes each file independently (Requirement 7.4)
  → Collects per-file results; a failed file does not stop others
  
Layer 4: Flask route handler
  → Returns HTTP 200 with per-file status array (not 500)
  → Returns HTTP 400 only for missing files in request
  
Layer 5: JavaScript frontend
  → Displays error messages inline in the upload section
  → Never navigates away from the page on error (Requirement 8.9)
```

### 9.2 Error Response Shapes

| Scenario | HTTP Code | Response |
|----------|-----------|----------|
| No files in request | 400 | `{"error": "No files provided."}` |
| Invalid extension | 200 | Per-file `{"status": "failed", "error": "..."}` |
| File too large | 200 | Per-file `{"status": "failed", "error": "..."}` |
| Extraction exception | 200 | Per-file `{"status": "failed", "error": "..."}` |
| FAISS failure | 500 | `{"error": "Vector store error: ..."}` |

### 9.3 Logging

All exceptions are logged with `logging.error(exc_info=True)` before being converted to user-facing messages. This means the full traceback appears in the server logs while only a clean message reaches the user.

```python
import logging
logger = logging.getLogger(__name__)
# Usage:
logger.error("Extraction failed for '%s': %s", filename, exc, exc_info=True)
```

Configure logging in `app.py`:

```python
import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
```

---

## 10. Testing Strategy

### 10.1 Test Framework

- **pytest** — standard Python testing framework
- **pytest-tmp-path** — built-in fixture for temporary directories (no cleanup needed)
- No external test database; all tests are self-contained

### 10.2 `tests/conftest.py` — Shared Fixtures

```python
# tests/conftest.py
import pytest
from pathlib import Path
import io

@pytest.fixture
def sample_pdf_path(tmp_path):
    """Creates a minimal real PDF file for testing."""
    import pypdf
    # Build a 1-page PDF programmatically
    ...
    return pdf_path

@pytest.fixture
def upload_folder(tmp_path):
    folder = tmp_path / "uploads"
    folder.mkdir()
    return folder

@pytest.fixture
def vector_store_dir(tmp_path):
    d = tmp_path / "vector_store"
    d.mkdir()
    return d
```

### 10.3 `tests/test_document_ingestion.py`

| Test | What it verifies | Requirement |
|------|-----------------|-------------|
| `test_extract_pdf` | PDF loader returns non-empty text | 2.1 |
| `test_extract_docx` | DOCX loader returns paragraph text | 2.2 |
| `test_extract_csv` | CSV loader returns pipe-delimited rows | 2.3 |
| `test_extract_txt` | TXT loader returns UTF-8 content | 2.4 |
| `test_invalid_extension_rejected` | `.exe` file returns `failed` status | 1.2 |
| `test_empty_pdf_fails` | Empty PDF sets status to `failed` | 2.5 |
| `test_oversized_file_rejected` | 51 MB file returns size error | 1.3 |
| `test_duplicate_filename_no_overwrite` | Second upload gets `_1` suffix | 1.5 |
| `test_document_record_fields` | All required fields present in record | 3.1 |

### 10.4 `tests/test_rag_pipeline.py`

| Test | What it verifies | Requirement |
|------|-----------------|-------------|
| `test_chunk_non_empty_text` | Returns list of Chunk dicts | 4.1 |
| `test_chunk_overlap` | Adjacent chunks share `chunk_overlap` chars | 4.2 |
| `test_chunk_metadata` | Each chunk has `document_id`, `source_file`, `chunk_index` | 4.3 |
| `test_chunk_empty_text` | Returns `[]` without error | 4.6 |
| `test_no_empty_chunks` | No chunk has empty/whitespace-only text | 4.5, 11.4 |
| `test_embedding_count_equals_chunk_count` | `len(embeddings) == len(chunks)` | 5.1, 11.5 |
| `test_embedding_dimension_consistent` | All vectors have same length | 5.6 |
| `test_embedding_empty_input` | Returns `[]` without error | 5.4 |
| `test_vector_store_add_and_count` | `vector_count` increases correctly | 6.2 |
| `test_vector_store_round_trip` | save → load → `ntotal` unchanged | 6.7, 11.6 |
| `test_vector_store_empty_add` | Adding `[]` leaves count unchanged | 6.5 |
| `test_full_pipeline_no_exception` | End-to-end runs to `completed` | 7.1, 11.3 |

### 10.5 Property-Based Tests

The following properties are suitable for property-based testing using `hypothesis`:

**Property 1: No-empty-chunk property (Requirement 11.4)**
*For any* non-empty string input to `chunk_document`, every Chunk in the returned list shall have at least one non-whitespace character.
**Validates: Requirements 4.5**

**Property 2: Embedding count invariant (Requirement 11.5)**
*For any* non-empty list of Chunks, the number of Embeddings returned by `generate()` shall equal the number of input Chunks.
**Validates: Requirements 5.1**

**Property 3: Vector dimension consistency**
*For any* list of two or more Chunks, all Embeddings produced by the same `EmbeddingGenerator` instance shall have identical vector length.
**Validates: Requirements 5.6**

**Property 4: Vector store round-trip persistence (Requirement 11.6)**
*For any* sequence of `add()` calls followed by `save()` and a fresh `load()`, the loaded index shall contain exactly the same number of vectors as before saving.
**Validates: Requirements 6.7**

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: No-Empty-Chunk Property

*For any* Document_Record with non-empty extracted text, every Chunk returned by `chunk_document()` shall contain at least one non-whitespace character.

**Validates: Requirements 4.5, 11.4**

### Property 2: Full-Text Coverage Property

*For any* Document_Record, the concatenation of all non-overlapping segments from the produced Chunks shall cover every character of the original extracted text without omission.

**Validates: Requirements 4.7**

### Property 3: Embedding Count Invariant

*For any* non-empty list of Chunks, the number of Embeddings returned by `EmbeddingGenerator.generate()` shall equal the number of input Chunks.

**Validates: Requirements 5.1, 5.3, 11.5**

### Property 4: Embedding Dimension Consistency

*For any* list of two or more Chunks processed by the same `EmbeddingGenerator` instance, all returned Embeddings shall have identical vector dimensionality.

**Validates: Requirements 5.6**

### Property 5: Vector Store Round-Trip Persistence

*For any* sequence of `VectorStore.add()` calls followed by `VectorStore.save()` and a fresh `VectorStore` initialisation pointing at the same directory, the reloaded index shall contain exactly as many vectors as the index held before saving.

**Validates: Requirements 6.7, 11.6**

### Property 6: Per-File Independent Processing

*For any* batch of uploaded files containing at least one invalid file and at least one valid file, the valid file shall reach `processing_status = "completed"` regardless of the invalid file's failure.

**Validates: Requirements 7.4**

---

## Dependencies

```
# requirements.txt
flask>=3.0.0
pypdf>=4.0.0
python-docx>=1.1.0
pandas>=2.0.0
sentence-transformers>=2.7.0
faiss-cpu>=1.8.0
werkzeug>=3.0.0
python-dotenv>=1.0.0
numpy>=1.26.0
pytest>=8.0.0
hypothesis>=6.100.0   # for property-based tests
```

> `faiss-cpu` is the CPU-only build. If a GPU is available, replace with `faiss-gpu`.

---

## Security Considerations

1. **Filename sanitisation** — `werkzeug.utils.secure_filename()` strips path traversal characters (`../`) from every uploaded filename before anything is written to disk.
2. **Extension-only type check** — We validate by extension before reading file content, so a malicious payload disguised as a `.pdf` is never executed, only read as text.
3. **No hardcoded secrets** — All paths, keys, and model names come from environment variables or `.env`.
4. **Directory auto-creation** — `mkdir(parents=True, exist_ok=True)` on startup; no directory traversal possible because paths come from configuration, not user input.
5. **Flask `MAX_CONTENT_LENGTH`** — Set to 50 MB, so Flask rejects oversized requests at the HTTP layer before Python code runs.
