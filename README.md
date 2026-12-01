# AI Project Intelligence & Risk Advisor — Milestone 1 & Milestone 2

An enterprise Flask & RAG platform for ingesting project documents (PDF, DOCX, CSV, TXT), indexing them in a FAISS vector store, and running three independent RAG-grounded AI agents to extract project scope & deliverables, detect risks & delivery forecasts, and identify blockers & action items.

---

## Implemented Scope

### Milestone 1 — Foundation
- **Document Ingestion** (`ingestion/`) — Upload, validate (extension + 50 MB + empty file checks), and extract text from PDF, DOCX (paragraphs + tables), CSV, and TXT files.
- **RAG Pipeline** (`rag/`) — Text preprocessing (`preprocessing.py`), sliding-window chunking (`chunking.py`), Sentence Transformers embeddings (`all-MiniLM-L6-v2`, `embeddings.py`), FAISS `IndexFlatL2` persistence and similarity retrieval (`vector_store.py`).
- **Shared Data Models** (`models.py`) — TypedDict contracts for documents, chunks, embeddings, scope, risks, forecasts, blockers, decisions, and action items.
- **Enterprise Dashboard UI** (`templates/index.html`, `static/`) — Dark-navy sidebar, live metrics, drag-and-drop upload.

### Milestone 2 — Multi-Agent Implementation & Dashboard Integration
- **Agent 1 (`agents/scope_agent.py`)** — Extracts project name, objectives, goals, scope, deliverables, milestones, timelines, responsibilities, and requirements with source attribution and `explicit` vs `inferred` labels.
- **Agent 2 (`agents/risk_agent.py`)** — Identifies schedule, deadline, dependency, resource, requirement, deliverable, and planning risks, separates document-supported risks from risks inferred from missing information, detects dependency gaps, and builds an evidence-grounded delivery forecast.
- **Agent 3 (`agents/blocker_agent.py`)** — Extracts blockers, unresolved issues, pending vs confirmed decisions, action items (defaulting missing owners to `"Not assigned"` and missing deadlines to `"Not specified"`), and recommended next actions.
- **Dashboard Integration** (`routes/api.py`, `templates/index.html`, `static/js/dashboard.js`) — `Analyze Project` button triggers `POST /api/analyze`, updating Scope & Deliverables, Risk Analysis, Delivery Forecast, Blockers & Issues, and Action Items with an interactive Supporting Evidence modal.
- **Sample Dataset & Automated Tests** (`sample_data/`, `tests/`) — 52 automated `pytest` tests covering ingestion, RAG retrieval, all three agents, and Flask API integration.

---

## Prerequisites

- Python 3.10+
- pip

---

## Installation

```bash
cd "INFOSYS PROJECT"

# (Optional) Create a virtual environment
python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -r requirements.txt
```

> **Note:** On the first run, `sentence-transformers` downloads `all-MiniLM-L6-v2` (~90 MB) and caches it locally. Subsequent runs load from the local cache automatically (even offline).

---

## Configuration

Copy `.env.example` to `.env` and adjust values if needed:

```bash
copy .env.example .env
```

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | `change-me-in-production` | Flask secret key |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence Transformers model name |
| `CHUNK_SIZE` | `500` | Characters per chunk |
| `CHUNK_OVERLAP` | `50` | Overlap between adjacent chunks |

---

## Quick Start

```bash
python app.py
```

Open your browser at **http://localhost:5000**

1. Go to **Document Upload** and upload project files (you can use the 4 files in `sample_data/`).
2. Click **Upload Documents** and verify processing status in **Dashboard Overview**.
3. Click **Analyze Project** to run all three Milestone 2 agents.
4. Inspect **Scope & Deliverables**, **Risk Analysis**, **Delivery Forecast**, **Blockers & Issues**, and **Action Items**, clicking **Inspect Evidence** to trace items back to source chunks.

---

## Running Tests

```bash
pytest tests/ -v --tb=short
```

Expected output: **52 passed** across:
- `tests/test_document_ingestion.py`
- `tests/test_rag_pipeline.py`
- `tests/test_milestone2_agents.py`

---

## API Reference

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | `GET` | Serves the single-page enterprise dashboard |
| `/api/upload` | `POST` | Accepts `multipart/form-data` (`files`), runs ingestion + RAG indexing |
| `/api/status` | `GET` | Returns document, chunk, and vector counts plus uploaded file list |
| `/api/analyze` | `POST` | Runs `ScopeAgent`, `RiskAgent`, and `BlockerAgent` over FAISS chunks |
| `/api/analysis` | `GET` | Returns the latest persisted multi-agent analysis JSON |

---

## Project Structure

```
INFOSYS PROJECT/
│
├── app.py                          # Flask application factory
├── config.py                       # Centralised configuration
├── models.py                       # Shared TypedDict data models (M1 + M2)
├── requirements.txt
├── .env.example
├── ARCHITECTURE.md                 # System & multi-agent architecture
├── MILESTONE_COMPLETION_REPORT.md  # Verification & completion status
├── README.md
│
├── ingestion/                      # Document ingestion (PDF, DOCX, CSV, TXT)
├── rag/                            # Preprocessing, chunking, embeddings, FAISS store
├── pipeline/                       # End-to-end ingestion orchestration
├── agents/                         # BaseAgent, ScopeAgent, RiskAgent, BlockerAgent
├── routes/                         # Flask blueprints (api.py, ui.py)
├── templates/index.html            # Enterprise dashboard HTML
├── static/                         # CSS & JS frontend assets
├── sample_data/                    # Sample PDF, DOCX, CSV, TXT validation dataset
├── data/                           # Runtime uploads & FAISS index (git-ignored)
└── tests/                          # Automated pytest test suites
```

---

## Supported File Formats

| Format | Library | Notes |
|--------|---------|-------|
| PDF | `pypdf` | Extracts text across all pages |
| DOCX | `python-docx` | Extracts non-empty paragraphs and tables |
| CSV | `pandas` | Converts each row to `col=val \| col=val` |
| TXT | built-in | Reads UTF-8 text |

**Max file size:** 50 MB per file
