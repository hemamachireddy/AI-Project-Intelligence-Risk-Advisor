# ARCHITECTURE.md — AI Project Intelligence & Risk Advisor

> **Milestone 1 & Milestone 2** | Last updated: 2026  
> This document is the authoritative reference for system design, RAG retrieval pipeline, shared data models, and the implemented multi-agent architecture.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [System Architecture](#2-system-architecture)
3. [Technology Stack](#3-technology-stack)
4. [Document Ingestion Workflow](#4-document-ingestion-workflow)
5. [RAG Architecture](#5-rag-architecture)
6. [Chunking Process](#6-chunking-process)
7. [Embedding Generation](#7-embedding-generation)
8. [Vector DB Indexing](#8-vector-db-indexing)
9. [Document Data Model](#9-document-data-model)
10. [Future Multi-Agent Architecture](#10-future-multi-agent-architecture)

---

## 1. Project Overview

The **AI Project Intelligence & Risk Advisor** is a Flask-based web application designed to help project managers transform unstructured project documents into an intelligent, queryable knowledge base. Users upload documents in PDF, DOCX, CSV, or TXT format; the system automatically validates, extracts, chunks, embeds, and indexes the content using a Retrieval-Augmented Generation (RAG) pipeline.

### Problem Statement

Project managers accumulate large volumes of documents — proposals, SRS documents, meeting notes, progress reports, and task lists — that are rarely interconnected. Extracting insights from this scattered corpus is time-consuming and error-prone. This platform unifies all project knowledge into a single vector-indexed store, enabling semantic retrieval and future AI-powered analysis.

### Milestone 1 & Milestone 2 Scope

- **Milestone 1 (Foundation):**
  - **Document Ingestion Module** (`ingestion/`) — upload, validate, and extract text from PDF, DOCX, CSV, and TXT files
  - **RAG Pipeline** (`rag/`) — preprocess text (`preprocessing.py`), chunk text (`chunking.py`), generate 384-dim embeddings (`embeddings.py`), index in FAISS (`vector_store.py`), and perform similarity-based retrieval (`VectorStore.query()`)
  - **Shared Data Models** (`models.py`) — `DocumentRecord`, `Chunk`, `Embedding`, plus reusable Milestone 2 agent output models
  - **Enterprise Dashboard UI** — single-page Flask dashboard (`templates/index.html`, `static/css/`, `static/js/`)

- **Milestone 2 (Multi-Agent Implementation & Dashboard Integration):**
  - **Agent 1 — Scope & Deliverable Extraction Agent** (`agents/scope_agent.py`)
  - **Agent 2 — Risk Detection & Delivery Forecasting Agent** (`agents/risk_agent.py`)
  - **Agent 3 — Blocker & Action Item Identification Agent** (`agents/blocker_agent.py`)
  - **Flask API & UI Integration** (`routes/api.py`) — `/api/analyze` and `/api/analysis` wired to the dashboard's Scope, Risk Analysis, Delivery Forecast, Blockers, and Action Items views

Future milestones (Milestone 3+) can add conversational Q&A and automated report generation on top of this architecture (see [Section 10](#10-multi-agent-architecture)).

### Key Design Principles

| Principle | How it is applied |
|---|---|
| **Separation of concerns** | Each folder maps to exactly one concern: ingestion, RAG, pipeline orchestration, frontend |
| **Fail-safe error handling** | A failed document never crashes the application or blocks other documents |
| **Configuration over code** | All tuneable parameters live in `config.py` and `.env`; no magic numbers in source code |
| **Traceability** | Every chunk and embedding carries the Document ID and source filename back to its origin |
| **Extensibility** | Interfaces are designed so components (loaders, vector DB, embedding model) can be swapped without touching other layers |

---

## 2. System Architecture

The system is organised into four horizontal layers. Each layer communicates only with the layer directly below it, keeping dependencies one-directional and testable in isolation.

### Layer Summary

| Layer | Components | Responsibility |
|---|---|---|
| **Presentation** | `templates/index.html`, `static/css/`, `static/js/` | Renders the enterprise dashboard; communicates with the API layer via `fetch()` |
| **API** | `routes/api.py`, `routes/ui.py` | Accepts HTTP requests, delegates to business logic, formats JSON responses |
| **Business Logic** | `ingestion/`, `rag/`, `pipeline/` | Document processing, chunking, embedding generation, vector indexing |
| **Storage** | `data/uploads/`, `data/vector_store/` | Persists uploaded files and the FAISS index + metadata on the local filesystem |

### Architecture Diagram

```mermaid
graph TD
    Browser["Browser\n(Enterprise Dashboard UI)"] -->|POST /api/upload| Flask["Flask Application\n(app.py + routes/)"]
    Browser -->|GET /api/status| Flask
    Browser -->|POST /api/analyze & GET /api/analysis| Flask
    Flask --> Ingestion["Document Ingestion Module\n(ingestion/)"]
    Flask --> Pipeline["Ingestion Pipeline\n(pipeline/ingest_pipeline.py)"]
    Flask --> Agents["Multi-Agent Layer\n(agents/: Scope, Risk, Blocker)"]
    Ingestion -->|DocumentRecord| Pipeline
    Pipeline --> RAG["RAG Pipeline\n(preprocessing -> chunking -> embeddings -> FAISS)"]
    Agents -->|Similarity Queries| RAG
    Ingestion --> FS1["data/uploads/\n(saved files)"]
    RAG --> FS2["data/vector_store/\n(faiss.index + metadata.json)"]
```

### Folder Structure

```
INFOSYS PROJECT/
│
├── app.py                        # Flask application factory; registers blueprints
├── config.py                     # Centralised configuration (paths, model names, limits)
├── models.py                     # Shared TypedDict data models (M1 + M2)
├── requirements.txt              # Python dependencies
├── .env.example                  # Environment variable template
├── ARCHITECTURE.md               # This file
├── README.md                     # Setup, usage, and testing guide
├── MILESTONE_COMPLETION_REPORT.md
│
├── ingestion/                    # Document Ingestion Module
│   ├── __init__.py
│   ├── validators.py             # Extension and size validation
│   ├── pdf_loader.py             # PDF text extraction via PyPDF
│   ├── docx_loader.py            # DOCX paragraph & table extraction via python-docx
│   ├── csv_loader.py             # CSV text extraction via Pandas
│   ├── txt_loader.py             # TXT text extraction (UTF-8)
│   └── document_processor.py     # Orchestrates validation + loader dispatch
│
├── rag/                          # RAG Pipeline Module
│   ├── __init__.py
│   ├── preprocessing.py          # Text cleaning & whitespace/control-char normalization
│   ├── chunking.py               # Overlapping text chunking
│   ├── embeddings.py             # Sentence Transformer embedding generation
│   └── vector_store.py           # FAISS index storage + similarity retrieval
│
├── pipeline/                     # End-to-end pipeline orchestration
│   ├── __init__.py
│   └── ingest_pipeline.py        # Chains ingestion -> preprocessing -> chunking -> embedding -> indexing
│
├── agents/                       # Milestone 2 Multi-Agent Layer
│   ├── __init__.py
│   ├── base_agent.py             # Shared RAG retrieval & section/CSV parsing base
│   ├── scope_agent.py            # Agent 1: Scope & Deliverable Extraction
│   ├── risk_agent.py             # Agent 2: Risk Detection & Delivery Forecasting
│   ├── blocker_agent.py          # Agent 3: Blocker & Action Item Identification
│   └── agent_design.md           # Agent architecture design reference
│
├── routes/                       # Flask route blueprints
│   ├── api.py                    # /api/upload, /api/status, /api/analyze, /api/analysis
│   └── ui.py                     # / (serves dashboard HTML)
│
├── sample_data/                  # Sample project dataset (PDF, DOCX, CSV, TXT)
├── data/                         # Runtime data (git-ignored)
│   ├── uploads/                  # Saved uploaded files
│   └── vector_store/             # Persisted FAISS index + metadata.json + latest_analysis.json
│
├── static/
│   ├── css/dashboard.css         # Enterprise dashboard styles
│   └── js/dashboard.js           # Upload, multi-agent analysis, evidence modal
│
├── templates/
│   └── index.html                # Single-page enterprise dashboard
│
└── tests/
    ├── conftest.py               # Shared pytest fixtures
    ├── test_document_ingestion.py
    ├── test_rag_pipeline.py
    └── test_milestone2_agents.py # Sample dataset, RAG retrieval, 3 agents & Flask E2E tests
```

### End-to-End Data Flow

```mermaid
sequenceDiagram
    actor PM as Project Manager
    participant UI as Dashboard (HTML/JS)
    participant API as Flask API (/api/upload)
    participant DP as document_processor.py
    participant Loader as Format Loader (pdf/docx/csv/txt)
    participant CK as chunking.py
    participant EG as embeddings.py
    participant VS as vector_store.py
    participant FS as Filesystem (data/)

    PM->>UI: Select files and click Upload
    UI->>API: POST /api/upload (multipart/form-data)
    API->>DP: process_file(file, upload_folder)
    DP->>DP: validate_extension() + validate_size()
    DP->>FS: Save sanitised file to data/uploads/
    DP->>Loader: extract_text(file_path)
    Loader-->>DP: extracted_text (string)
    DP-->>API: DocumentRecord {status: "completed"}
    API->>CK: chunk_document(record)
    CK-->>API: List[Chunk]
    API->>EG: generate(chunks)
    EG-->>API: List[Embedding]
    API->>VS: add(embeddings) + save()
    VS->>FS: Write faiss.index + metadata.json
    API-->>UI: JSON {document_id, chunk_count, vector_count}
    UI->>API: GET /api/status
    API-->>UI: Updated metrics
    UI-->>PM: Dashboard metrics refreshed
```

---

## 3. Technology Stack

### Runtime Dependencies

| Library | Version | Purpose |
|---|---|---|
| **Python** | 3.10+ | Core runtime language |
| **Flask** | 3.x | Web framework; serves HTML and JSON API endpoints |
| **Werkzeug** | (bundled with Flask) | `secure_filename()` for safe file name sanitisation |
| **PyPDF** | 4.x | Extract text from PDF documents page by page |
| **python-docx** | 1.x | Extract paragraph text from DOCX documents |
| **Pandas** | 2.x | Read CSV files into DataFrames for structured text extraction |
| **Sentence Transformers** | 3.x | Load `all-MiniLM-L6-v2` model; encode text into 384-dim vectors |
| **FAISS (faiss-cpu)** | 1.x | High-performance nearest-neighbour vector index |
| **NumPy** | 1.x / 2.x | Array operations for vector preparation before FAISS insertion |
| **python-dotenv** | 1.x | Load `.env` files into environment variables at startup |

### Frontend

| Technology | Purpose |
|---|---|
| **Vanilla HTML5** | Single-page dashboard structure (`templates/index.html`) |
| **Vanilla CSS3** | Enterprise styling — dark navy sidebar, blue accents, responsive grid |
| **Vanilla JavaScript (ES6+)** | Fetch API calls, DOM manipulation, live metric refresh; no frameworks |

### Development & Testing

| Tool | Purpose |
|---|---|
| **pytest** | Test runner for unit and integration tests |
| **Hypothesis** | Property-based testing library for universally-quantified properties |

### Design Decisions

- **No frontend framework** — Vanilla JS keeps the frontend self-contained with zero build tooling. This is appropriate for Milestone 1; a framework can be introduced in later milestones if complexity warrants it.
- **FAISS flat (brute-force) index** — Exact search is correct for small-to-medium document collections. The interface is designed so an approximate index (IVF, HNSW) can be substituted later without changing any other code.
- **`all-MiniLM-L6-v2`** — Delivers a strong balance of semantic quality and inference speed (384 dimensions, ~80 MB on disk). The model name is configuration-driven so it can be upgraded without code changes.
- **Local filesystem storage** — Removes cloud dependencies for Milestone 1. The storage abstraction in `vector_store.py` can be replaced with S3, GCS, or a managed vector DB in future milestones.

---

## 4. Document Ingestion Workflow

The ingestion module (`ingestion/`) is the system's entry point for all uploaded content. It is responsible for validation, safe file storage, and format-specific text extraction.

### Workflow Steps

```mermaid
flowchart TD
    A[Receive uploaded file] --> B{Valid extension?}
    B -- No --> C[Return failed DocumentRecord\nwith error message]
    B -- Yes --> D{Within 50 MB size limit?}
    D -- No --> C
    D -- Yes --> E[Sanitise filename with secure_filename]
    E --> F{Filename collision?}
    F -- Yes --> G[Append counter suffix\ne.g. report_1.pdf]
    G --> H[Save file to data/uploads/]
    F -- No --> H
    H --> I[Dispatch to format-specific loader]
    I --> J{Extraction successful?}
    J -- No --> K[Set status=failed\nlog exception]
    J -- Yes --> L{Text is non-empty?}
    L -- No --> K
    L -- Yes --> M[Set status=completed\nReturn DocumentRecord]
```

### Validation Rules

| Check | Rule | Action on failure |
|---|---|---|
| File extension | Must be one of: `pdf`, `docx`, `csv`, `txt` | Reject; return error message with filename and extension |
| File size | Must not exceed 50 MB | Reject; return error message with actual size |
| Filename sanitisation | Applied via `werkzeug.utils.secure_filename` | Always applied before any disk write |
| Filename collision | Detected by checking if the target path already exists | Append `_1`, `_2`, … until a unique path is found |
| Empty content | Text after extraction must contain at least one non-whitespace character | Set status to `failed` |

### Format-Specific Loaders

Each loader exposes a single function with the same signature, making them interchangeable:

```python
def extract_text(file_path: Path) -> str:
    """Returns extracted text, or raises an exception on failure."""
```

| Loader | Library | Extraction strategy |
|---|---|---|
| `pdf_loader.py` | PyPDF | Iterates every page via `PdfReader`; concatenates `page.extract_text()` results with newlines |
| `docx_loader.py` | python-docx | Iterates `doc.paragraphs`; joins non-empty paragraph `.text` values with newlines |
| `csv_loader.py` | Pandas | Reads with `pd.read_csv()`; converts each row to `"col=val \| col=val"` format, one row per line |
| `txt_loader.py` | Built-in | `Path.read_text(encoding="utf-8")` — single call, no dependencies |

### Error Isolation

The `document_processor.py` orchestrator wraps every loader call in a `try/except`. Failures are recorded in `DocumentRecord.error_message` and the status is set to `"failed"`. The application never raises an unhandled exception from the ingestion layer. Multiple files uploaded together are processed independently — a failure in one file does not prevent processing of the others.

---

## 5. RAG Architecture

Retrieval-Augmented Generation (RAG) converts uploaded project documents into dense vector embeddings, indexes them in FAISS, and retrieves the most semantically relevant chunks to ground multi-agent analysis. Both the **indexing pipeline** (Milestone 1) and the **retrieval + multi-agent pipeline** (Milestone 2) are implemented.

### RAG Pipeline Overview

```mermaid
graph LR
    DR["DocumentRecord\n(extracted_text)"] --> PP["Preprocessor\n(preprocessing.py)"]
    PP --> CK["Chunker\n(chunking.py)"]
    CK --> |"List[Chunk]"| EG["EmbeddingGenerator\n(embeddings.py)"]
    EG --> |"List[Embedding]"| VS["VectorStore\n(vector_store.py)"]
    VS --> |"faiss.index\nmetadata.json"| FS["data/vector_store/"]
    FS --> |"query(vector, top_k)"| BA["BaseAgent.retrieve_multi()\n(agents/base_agent.py)"]
    BA --> A123["ScopeAgent / RiskAgent / BlockerAgent"]
```

### Component Responsibilities

| Component | Input | Output | Key guarantee |
|---|---|---|---|
| `preprocessing.py` | Raw extracted text | Normalized text | Uniform newlines, control chars removed |
| `chunking.py` | `DocumentRecord` | `List[Chunk]` | Full text coverage; no empty chunks |
| `embeddings.py` | `List[Chunk]` | `List[Embedding]` | One embedding per chunk; consistent 384-dim vectors |
| `vector_store.py` | `List[Embedding]` | Persisted FAISS index + retrieval hits | Round-trip save/load; `query()` returns traceable metadata |

### Pipeline Orchestration (`pipeline/ingest_pipeline.py`)

The pipeline module chains the three RAG components in sequence after the ingestion module completes. It is called by the Flask API route handler and processes each document independently:

```
document_processor.process_file()
    → chunking.chunk_document()
    → embeddings.EmbeddingGenerator.generate()
    → vector_store.VectorStore.add() + .save()
```

A failure at any stage sets the `DocumentRecord.processing_status` to `"failed"` and returns a descriptive error message without affecting other documents in the same upload batch.

---

## 6. Chunking Process

### Why Chunking is Necessary

Embedding models have a maximum input length (typically 256–512 tokens). A full project proposal may contain tens of thousands of words. Chunking splits the extracted text into segments that fit within the model's context window while preserving enough context in each segment to be semantically meaningful.

### Algorithm

The chunker uses a **sliding window** approach with configurable size and overlap:

```
chunk_size    = 500 characters (default)
chunk_overlap = 50  characters (default)
step          = chunk_size - chunk_overlap = 450 characters

Position 0   → Chunk 0: text[0:500]
Position 450 → Chunk 1: text[450:950]
Position 900 → Chunk 2: text[900:1400]
...
```

The 50-character overlap ensures that content near a chunk boundary appears in both adjacent chunks, preventing important context from being lost due to an arbitrary split point.

### Coverage Guarantee

Because each step advances by `chunk_size - chunk_overlap` (which is strictly less than `chunk_size`), every character in the original text is covered by at least one chunk. No content is silently dropped.

### Configuration

| Parameter | Default | Environment variable |
|---|---|---|
| `chunk_size` | 500 characters | `CHUNK_SIZE` |
| `chunk_overlap` | 50 characters | `CHUNK_OVERLAP` |

Both values can be overridden in `.env` without modifying code.

### Chunk Data Shape

Each `Chunk` carries enough metadata to trace it back to its source:

```python
{
    "document_id": "a1b2c3d4",         # Links to DocumentRecord.document_id
    "source_file": "proposal.pdf",     # Original filename (human-readable)
    "chunk_index": 0,                  # Zero-based position within the document
    "text":        "The project scope covers..."  # The text content
}
```

### Edge Cases

| Input condition | Behaviour |
|---|---|
| Empty extracted text | Returns an empty list immediately; no exception raised |
| Text shorter than `chunk_size` | Produces a single chunk containing the full text |
| Whitespace-only segment | Skipped; `chunk_index` does not increment for skipped segments |

---

## 7. Embedding Generation

### What is an Embedding?

An embedding is a fixed-length array of floating-point numbers that encodes the semantic meaning of a piece of text. The `all-MiniLM-L6-v2` model maps every chunk of text to a 384-dimensional vector. Texts with similar meaning produce vectors that are geometrically close to each other, enabling semantic similarity search.

### Model: `all-MiniLM-L6-v2`

| Property | Value |
|---|---|
| Provider | Sentence Transformers (Hugging Face) |
| Output dimension | 384 |
| Model size on disk | ~80 MB |
| Distance metric used | L2 (Euclidean) — matched by FAISS `IndexFlatL2` |
| Configuration key | `EMBEDDING_MODEL` in `config.py` / `.env` |

The model is loaded once at application start and reused for all subsequent requests. Loading is expensive (~1–2 seconds); reuse keeps per-request latency low.

### `EmbeddingGenerator` Class

```
EmbeddingGenerator
├── __init__(model_name)   → loads SentenceTransformer model once
├── generate(chunks)       → returns List[Embedding]
└── dimension              → int (384 for all-MiniLM-L6-v2)
```

The `generate()` method:
1. Extracts the `text` field from each `Chunk` into a plain string list
2. Calls `model.encode(texts, convert_to_numpy=True)` to get a 2-D NumPy array (one row per chunk)
3. Pairs each row with its source `Chunk` metadata to build `Embedding` dicts
4. Returns the list in the same order as the input chunks

### Embedding Data Shape

```python
{
    "document_id": "a1b2c3d4",
    "source_file": "proposal.pdf",
    "chunk_index": 0,
    "chunk_text":  "The project scope covers...",  # Stored for retrieval display
    "vector":      [0.023, -0.117, 0.441, ...]     # 384 floats
}
```

`chunk_text` is preserved in the embedding so that when a future query retrieves a vector from FAISS, the original text can be shown to the user without a secondary lookup.

### Error Handling

If the Sentence Transformers model raises an exception during encoding, `EmbeddingGenerator.generate()` wraps it in a descriptive `ValueError` that identifies the batch size and original error. The exception propagates to `ingest_pipeline.py`, which records it in the `DocumentRecord.error_message`.

---

## 8. Vector DB Indexing

### FAISS Overview

[FAISS](https://github.com/facebookresearch/faiss) (Facebook AI Similarity Search) is a high-performance library for nearest-neighbour search over dense vectors. It stores all embedding vectors and, given a query vector, can return the *k* most similar stored vectors in sub-millisecond time for typical document collection sizes.

### Index Type: `IndexFlatL2`

Milestone 1 uses a **flat L2 index** — an exact brute-force search over all stored vectors using Euclidean distance. This is the simplest and most correct index type, appropriate when the number of documents is in the hundreds to low thousands.

| Index type | Search | Accuracy | When to upgrade |
|---|---|---|---|
| `IndexFlatL2` (current) | Exact | 100% | When index size exceeds ~1 M vectors |
| `IndexIVFFlat` (future) | Approximate | ~95–99% | Medium-scale collections |
| `IndexHNSWFlat` (future) | Approximate | ~99%+ | High-throughput production |

The `VectorStore` interface is designed so the index type can be changed in `vector_store.py` without touching any other module.

### Persistence Strategy

The vector store persists two files to `data/vector_store/`:

| File | Contents |
|---|---|
| `faiss.index` | Binary FAISS index (all vectors, written by `faiss.write_index`) |
| `metadata.json` | JSON array of metadata dicts (one entry per vector, in insertion order) |

Metadata is written to a temporary file (`metadata.tmp.json`) first, then atomically renamed to `metadata.json`. This prevents partial writes from corrupting the metadata if the process is interrupted mid-save.

On startup, if both files exist, the vector store loads them. If either file is missing (e.g., first run or deleted), a fresh empty index is created.

### `VectorStore` Class Interface

```
VectorStore(store_dir, dimension)
├── add(embeddings: List[Embedding])  → inserts vectors + metadata; no-op on empty list
├── save()                            → persists index and metadata to disk (atomic)
└── vector_count                      → int (number of vectors currently indexed)
```

### Round-Trip Guarantee

For any sequence of `add()` → `save()` → (new `VectorStore` instance) → load, the number of vectors in the reloaded index equals the number before saving. The metadata list preserves insertion order, so `metadata[i]` always corresponds to FAISS internal ID `i`.

---

## 9. Document Data Model

All data models are defined in `models.py` as Python `TypedDict` classes. Using `TypedDict` gives dictionary-style access (compatible with JSON serialisation) while providing type hints that static analysers and IDEs can check.

### `DocumentRecord`

The primary output of the Document Ingestion Module. Carries all information about one uploaded file through the entire pipeline.

```python
class DocumentRecord(TypedDict):
    document_id:        str            # UUID4 hex[:8] — unique within session
    original_filename:  str            # Filename as the user named it (never modified)
    sanitised_filename: str            # werkzeug.secure_filename() result, saved to disk
    file_type:          str            # "pdf" | "docx" | "csv" | "txt"
    extracted_text:     str            # Full text extracted from the document
    upload_timestamp:   str            # ISO 8601, e.g. "2025-01-15T10:30:00Z"
    processing_status:  str            # "pending" | "completed" | "failed"
    error_message:      Optional[str]  # Set only when processing_status == "failed"
```

**Status lifecycle:**

```
pending → completed   (normal path)
pending → failed      (validation, extraction, or pipeline error)
```

### `Chunk`

Produced by `chunking.py`. Represents one overlapping text segment from a document.

```python
class Chunk(TypedDict):
    document_id:  str   # Links back to DocumentRecord.document_id
    source_file:  str   # DocumentRecord.original_filename (human-readable)
    chunk_index:  int   # Zero-based position within the document
    text:         str   # Text content of this chunk (at least 1 non-whitespace char)
```

### `Embedding`

Produced by `embeddings.py`. Wraps a `Chunk` with its numerical vector representation.

```python
class Embedding(TypedDict):
    document_id:  str         # Inherited from source Chunk
    source_file:  str         # Inherited from source Chunk
    chunk_index:  int         # Inherited from source Chunk
    chunk_text:   str         # Original text (preserved for retrieval display)
    vector:       List[float] # 384-dimensional vector from all-MiniLM-L6-v2
```

### Model Relationships

```
DocumentRecord (1)
    └──> Chunk (many)         [via chunk_document()]
              └──> Embedding (1-to-1)   [via EmbeddingGenerator.generate()]
                        └──> FAISS vector + metadata entry (1-to-1)
```

Every `Embedding` and every `Chunk` carries `document_id` and `source_file` so the full lineage from a FAISS retrieval result back to the original file is always traceable.

---

## 10. Multi-Agent Architecture

Milestone 2 implements the three independent RAG-grounded agents inside `agents/`, sharing a common `BaseAgent` (`agents/base_agent.py`) and shared `TypedDict` contracts in `models.py`.

### Overview

```mermaid
graph TD
    VS["FAISS Vector Store\n(rag/vector_store.py)"] --> BA["BaseAgent Retrieval\n(agents/base_agent.py)"]
    BA --> A1["Agent 1: ScopeAgent\n(agents/scope_agent.py)"]
    BA --> A2["Agent 2: RiskAgent\n(agents/risk_agent.py)"]
    BA --> A3["Agent 3: BlockerAgent\n(agents/blocker_agent.py)"]
    A1 --> API["Flask API (/api/analyze)"]
    A2 --> API
    A3 --> API
    API --> UI["Enterprise Dashboard\n(Scope, Risk, Forecast, Blockers, Actions)"]
```

Each agent executes multi-query semantic retrieval over the FAISS index, extracts section-aware, CSV-row-aware, and sentence-level units strictly from retrieved chunks (never fabricating missing facts), preserves `source_document` and verbatim `evidence`, and returns structured JSON consumed by the Flask dashboard.

### Implemented Milestone 2 Agents

- **Agent 1 (`agents/scope_agent.py`)**: Extracts `project_name`, `objectives`, `goals`, `scope`, `deliverables`, `milestones`, `timelines`, `responsibilities`, and `requirements`, labelling each item as `explicit` or `inferred` and returning `"Not specified in uploaded documents."` when absent.
- **Agent 2 (`agents/risk_agent.py`)**: Identifies schedule, deadline, dependency, resource, requirement, deliverable, and planning risks with severity/likelihood/impact/mitigation/evidence, isolates `dependency_gaps`, distinguishes document-supported risks from risks inferred from missing information, and produces an evidence-grounded `delivery_forecast`.
- **Agent 3 (`agents/blocker_agent.py`)**: Extracts `blockers`, `unresolved_issues`, `pending_decisions` vs `confirmed_decisions`, `action_items` (defaulting missing owner to `"Not assigned"` and missing deadline to `"Not specified"`), and `recommended_next_actions`.

### Future Milestone 3+ Extensions

- **Agent 4: Documentation Generation Agent** (planned) — automated executive status briefings.
- **Project Health Scoring Module** (planned) — composite 0–100 health index.

---

### Agent 1: Scope & Deliverable Extraction Agent

**Role:** Automatically identifies and structures the declared scope, key deliverables, milestones, and acceptance criteria from uploaded project documents.

**Inputs:**
- Retrieved chunks from scope-related documents (proposals, SRS, project charters)
- Structured query: "List all deliverables and milestones"

**Outputs:**
```json
{
  "deliverables": ["Milestone 1: RAG pipeline", "Milestone 2: Risk agent"],
  "milestones": [{"name": "Milestone 1", "due_date": "2025-Q1"}],
  "acceptance_criteria": ["All documents indexed within 60s"]
}
```

**Planned interaction pattern:** The agent will be invoked after a successful document upload. It will query the vector store for scope-related content, pass the retrieved chunks to an LLM with a structured extraction prompt, and store the result in a `ProjectScope` record for display on the dashboard.

**Dashboard section:** Project Scope (currently shows a "planned for future milestone" placeholder).

---

### Agent 2: Risk Detection & Delivery Forecasting Agent

**Role:** Analyses project documents to surface delivery risks, timeline slippages, resource bottlenecks, and dependency conflicts. Produces a prioritised risk register with likelihood and impact ratings.

**Inputs:**
- Retrieved chunks from progress reports, meeting notes, and status updates
- Historical risk patterns (future: from a risk knowledge base)

**Outputs:**
```json
{
  "risks": [
    {
      "id": "R001",
      "description": "Third-party API integration not started",
      "likelihood": "high",
      "impact": "high",
      "mitigation": "Assign dedicated developer by Week 3"
    }
  ],
  "forecast": {"predicted_delivery": "2025-04-15", "confidence": 0.72}
}
```

**Planned interaction pattern:** Triggered on demand from the Risk Analysis dashboard section. Retrieves chunks containing risk-signal keywords, runs LLM-based risk extraction, and populates the risk register with structured entries sortable by severity.

**Dashboard section:** Risk Analysis (currently shows a "planned for future milestone" placeholder).

---

### Agent 3: Blocker & Action Item Identification Agent

**Role:** Scans meeting notes, standup logs, and issue reports for unresolved blockers, open action items, and pending decisions. Links each item to a responsible owner and due date where available.

**Inputs:**
- Retrieved chunks from meeting minutes, standup notes, action logs

**Outputs:**
```json
{
  "blockers": [
    {
      "id": "B001",
      "description": "Database schema approval pending",
      "owner": "Tech Lead",
      "raised_date": "2025-01-10",
      "status": "open"
    }
  ],
  "action_items": [
    {
      "id": "AI001",
      "description": "Share API spec with frontend team",
      "owner": "Backend Dev",
      "due_date": "2025-01-17"
    }
  ]
}
```

**Planned interaction pattern:** Runs automatically after documents are indexed. Results are surfaced on the Blocker Tracking dashboard section and can be exported to issue-tracking tools (Jira, GitHub Issues) in future integrations.

**Dashboard section:** Blocker Tracking (currently shows a "planned for future milestone" placeholder).

---

### Agent 4: Documentation Generation Agent

**Role:** Synthesises content from multiple project documents to generate polished output artefacts — executive summaries, sprint reports, stakeholder briefings, and README files.

**Inputs:**
- Full document corpus retrieved from the vector store
- Output format specification (e.g., "executive summary", "sprint retrospective")

**Outputs:**
- Generated markdown or plain-text document, returned to the dashboard for download

**Planned interaction pattern:** Invoked from the AI Assistant dashboard section. The user selects an output format, the agent retrieves relevant content, constructs a structured prompt with the retrieved context, and streams the LLM response to the UI.

**Dashboard section:** AI Assistant (currently shows a "planned for future milestone" placeholder).

---

### Project Health Scoring Module

**Role:** Aggregates outputs from all agents to compute an overall project health score (0–100) with a qualitative label (Healthy / At Risk / Critical). The score and its component breakdown are displayed prominently on the Dashboard Overview.

**Inputs:**
- `ProjectScope` record (from Agent 1)
- Risk register (from Agent 2)
- Blocker list (from Agent 3)
- Timeline data derived from document content

**Scoring dimensions:**

| Dimension | Weight | Source agent |
|---|---|---|
| Scope clarity | 25% | Scope & Deliverable Extraction Agent |
| Risk level | 30% | Risk Detection & Delivery Forecasting Agent |
| Blocker count & age | 25% | Blocker & Action Item Identification Agent |
| Timeline adherence | 20% | Risk Detection & Delivery Forecasting Agent |

**Output:**
```json
{
  "health_score": 74,
  "label": "At Risk",
  "breakdown": {
    "scope_clarity": 85,
    "risk_level": 60,
    "blocker_score": 70,
    "timeline_adherence": 80
  }
}
```

**Dashboard section:** Dashboard Overview (health score widget, planned for Milestone 3).

---

### Agent Interaction Architecture (Planned)

All agents will follow a common pattern:

1. **Query** — Agent constructs a semantic query and retrieves the top-*k* relevant chunks from the FAISS vector store
2. **Prompt** — Retrieved chunk texts are injected into a structured LLM prompt with output format instructions
3. **Parse** — LLM response is parsed into a structured JSON object matching the agent's output schema
4. **Store** — Results are persisted to a lightweight results store (JSON file or SQLite in Milestone 2)
5. **Serve** — Flask API endpoint returns the latest agent results to the dashboard on demand

This architecture keeps agents stateless and independently deployable. Each agent can be tested against the same vector store fixture without dependencies on other agents.

---

*For detailed agent interaction patterns and planned data interfaces, see `agents/agent_design.md`.*
