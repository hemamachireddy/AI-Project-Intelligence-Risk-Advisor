# Implementation Plan: AI Project Intelligence & Risk Advisor – Milestone 1

## Overview

This plan converts the full Milestone 1 design into ordered, atomic coding tasks. Each task builds on the previous ones. The phases follow the project brief: project structure → architecture docs → document ingestion → RAG pipeline → pipeline orchestration → Flask app → dashboard UI → automated tests → README and final integration.

Technology stack: Python, Flask, PyPDF, python-docx, Pandas, Sentence Transformers (`all-MiniLM-L6-v2`), FAISS, vanilla HTML/CSS/JS.

---

## Tasks

- [x] 1. Set up project folder structure and configuration
  - [x] 1.1 Create the full directory tree and all `__init__.py` package files
    - Create directories: `ingestion/`, `rag/`, `pipeline/`, `agents/`, `data/uploads/`, `data/vector_store/`, `routes/`, `static/css/`, `static/js/`, `static/icons/`, `templates/`, `tests/`
    - Add empty `__init__.py` to `ingestion/`, `rag/`, `pipeline/`, `routes/`, `tests/`
    - Create a `.gitignore` that excludes `data/`, `.env`, `__pycache__/`, `*.pyc`, `.venv/`
    - _Requirements: 1.4, 9.4_

  - [x] 1.2 Create `requirements.txt` with pinned dependency versions
    - Include: `flask>=3.0.0`, `pypdf>=4.0.0`, `python-docx>=1.1.0`, `pandas>=2.0.0`, `sentence-transformers>=2.7.0`, `faiss-cpu>=1.8.0`, `werkzeug>=3.0.0`, `python-dotenv>=1.0.0`, `numpy>=1.26.0`, `pytest>=8.0.0`, `hypothesis>=6.100.0`
    - _Requirements: Design §Dependencies_

  - [x] 1.3 Create `config.py` with the centralised `Config` class
    - Define `BASE_DIR`, `UPLOAD_FOLDER`, `VECTOR_STORE_DIR`, `MAX_FILE_SIZE_BYTES` (50 MB), `ALLOWED_EXTENSIONS`, `EMBEDDING_MODEL`, `CHUNK_SIZE` (500), `CHUNK_OVERLAP` (50), `SECRET_KEY`, `MAX_CONTENT_LENGTH`
    - Load overrides from `.env` via `python-dotenv`
    - Create a `.env` template file (`.env.example`) with placeholder values
    - _Requirements: 9.3, Design §2.2_

  - [x] 1.4 Create `models.py` with all three `TypedDict` data models
    - Implement `DocumentRecord`, `Chunk`, and `Embedding` TypedDicts exactly as specified in Design §3
    - Add module-level docstrings explaining each model's role
    - _Requirements: 3.1, 3.2, 3.3_

- [x] 2. Create architecture documentation
  - [x] 2.1 Write `ARCHITECTURE.md` at the project root
    - Include all ten required sections: Project Overview, System Architecture, Technology Stack, Document Ingestion Workflow, RAG Architecture, Chunking Process, Embedding Generation, Vector DB Indexing, Document Data Model, Future Multi-Agent Architecture
    - Embed at least one Mermaid diagram (copy the architecture graph from Design §Architecture)
    - _Requirements: 10.1, 10.2_

  - [x] 2.2 Write `agents/agent_design.md` documenting future agent roles
    - Document the design and intended role of each agent: Scope & Deliverable Extraction Agent, Risk Detection & Delivery Forecasting Agent, Blocker & Action Item Identification Agent, Documentation Generation Agent, Project Health Scoring Module
    - Include planned interaction patterns and data interfaces for each agent
    - _Requirements: 10.3, 10.4_

- [x] 3. Implement the document ingestion module
  - [x] 3.1 Implement `ingestion/validators.py`
    - Write `validate_extension(filename: str) -> tuple[bool, str]` — checks suffix against `ALLOWED_EXTENSIONS`
    - Write `validate_size(file_size_bytes: int, filename: str) -> tuple[bool, str]` — checks against 50 MB limit
    - Both functions must return `(True, "")` on success and `(False, descriptive_error_message)` on failure
    - _Requirements: 1.2, 1.3_

  - [x] 3.2 Implement the four format-specific text loaders
    - `ingestion/pdf_loader.py`: `extract_text(file_path: Path) -> str` using `pypdf.PdfReader`, concatenate all pages
    - `ingestion/docx_loader.py`: `extract_text(file_path: Path) -> str` using `python-docx`, join non-empty paragraphs
    - `ingestion/csv_loader.py`: `extract_text(file_path: Path) -> str` using `pandas.read_csv`, format each row as `"col=val | col=val"`
    - `ingestion/txt_loader.py`: `extract_text(file_path: Path) -> str` using `Path.read_text(encoding="utf-8")`
    - Each loader raises exceptions freely; no error swallowing
    - _Requirements: 2.1, 2.2, 2.3, 2.4_

  - [x] 3.3 Implement `ingestion/document_processor.py` — the ingestion orchestrator
    - Implement `process_file(file: FileStorage, upload_folder: Path) -> DocumentRecord`
    - Step 1 — validate extension and size; return a `_failed_record` immediately on failure
    - Step 2 — sanitise filename with `werkzeug.utils.secure_filename`, resolve naming collisions using `_unique_path()` (appends `_1`, `_2`, etc.), save bytes to disk
    - Step 3 — dispatch to the correct loader via `LOADER_MAP`; on empty text set status `"failed"`; on exception catch, log with `exc_info=True`, set status `"failed"`; on success set status `"completed"`
    - Assign `document_id = uuid.uuid4().hex[:8]` and `upload_timestamp` as ISO 8601 UTC string
    - _Requirements: 1.4, 1.5, 1.6, 2.5, 2.6, 2.7, 3.1, 3.2, 3.3, 9.1_

- [x] 4. Implement the RAG pipeline module
  - [x] 4.1 Implement `rag/chunking.py`
    - Write `chunk_document(record: DocumentRecord, chunk_size: int = 500, chunk_overlap: int = 50) -> List[Chunk]`
    - Return `[]` immediately when `extracted_text` is empty or whitespace-only
    - Use sliding window: advance by `chunk_size - chunk_overlap` on each iteration
    - Skip whitespace-only segments
    - Attach `document_id`, `source_file` (original filename), and zero-based `chunk_index` to every `Chunk`
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7_

  - [ ]* 4.2 Write property test for the no-empty-chunk property (Property 1)
    - Use `hypothesis` `@given(st.text(min_size=1))` to generate arbitrary non-empty strings
    - Assert that every `Chunk` in the result of `chunk_document` has `len(chunk["text"].strip()) > 0`
    - **Property 1: No-Empty-Chunk Property**
    - **Validates: Requirements 4.5, 11.4**

  - [x] 4.3 Implement `rag/embeddings.py` — the `EmbeddingGenerator` class
    - `__init__(self, model_name: str = "all-MiniLM-L6-v2")`: load `SentenceTransformer`, store dimension via `get_sentence_embedding_dimension()`
    - `generate(self, chunks: List[Chunk]) -> List[Embedding]`: return `[]` on empty input; call `model.encode(texts, convert_to_numpy=True)`; on exception raise `ValueError` with descriptive message and log
    - Preserve chunk order in the returned `Embedding` list
    - Store `chunk_text` in each `Embedding` for future retrieval display
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6_

  - [ ]* 4.4 Write property test for the embedding count invariant (Property 3)
    - Use `hypothesis` `@given(st.lists(st.text(min_size=1), min_size=1, max_size=10))` to generate chunk text lists
    - Build `Chunk` dicts from generated texts and assert `len(generator.generate(chunks)) == len(chunks)`
    - **Property 3: Embedding Count Invariant**
    - **Validates: Requirements 5.1, 5.3, 11.5**

  - [ ]* 4.5 Write property test for embedding dimension consistency (Property 4)
    - Use `hypothesis` `@given(st.lists(st.text(min_size=1), min_size=2, max_size=5))` to generate two or more chunk texts
    - Assert all returned `Embedding` vectors have identical `len(emb["vector"])`
    - **Property 4: Embedding Dimension Consistency**
    - **Validates: Requirements 5.6**

  - [x] 4.6 Implement `rag/vector_store.py` — the `VectorStore` class
    - `__init__(self, store_dir: Path, dimension: int)`: if `faiss.index` and `metadata.json` both exist, load them; otherwise create new `faiss.IndexFlatL2(dimension)`
    - `add(self, embeddings: List[Embedding]) -> None`: no-op on empty list; stack vectors into `np.float32` array; call `index.add()`; append metadata dicts to `_metadata`
    - `save(self) -> None`: call `faiss.write_index`; write metadata to a `.tmp` file then atomically rename to `metadata.json`; log and re-raise on exception without corrupting the existing file
    - `vector_count` property: return `self._index.ntotal`
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6_

  - [ ]* 4.7 Write property test for vector store round-trip persistence (Property 5)
    - Use `hypothesis` `@given(st.lists(st.text(min_size=1), min_size=1, max_size=5))` with `tmp_path` to generate embeddings
    - Call `store.add()`, record `count_before = store.vector_count`, call `store.save()`, create a new `VectorStore` from the same directory, assert `new_store.vector_count == count_before`
    - **Property 5: Vector Store Round-Trip Persistence**
    - **Validates: Requirements 6.7, 11.6**

- [x] 5. Checkpoint — verify ingestion and RAG modules
  - Ensure all tests pass for tasks 3 and 4, ask the user if questions arise.

- [x] 6. Implement end-to-end pipeline orchestration
  - [x] 6.1 Implement `pipeline/ingest_pipeline.py`
    - Write `ensure_directories(config) -> None`: call `mkdir(parents=True, exist_ok=True)` for `UPLOAD_FOLDER` and `VECTOR_STORE_DIR`
    - Write `run_pipeline(file: FileStorage, config) -> dict`: orchestrate `document_processor.process_file` → `chunk_document` → `EmbeddingGenerator.generate` → `VectorStore.add` → `VectorStore.save`; on any exception set status `"failed"` and record error; return dict with `document_id`, `filename`, `status`, `chunk_count`, `vector_count`, and optional `error`
    - Write `run_pipeline_batch(files: list, config) -> list`: call `run_pipeline` for each file independently and collect results; a failure in one file must not prevent processing of others
    - Instantiate `EmbeddingGenerator` once and reuse across all files in a batch
    - Instantiate `VectorStore` once per batch and persist after all files complete
    - _Requirements: 7.1, 7.2, 7.3, 7.4_

  - [ ]* 6.2 Write an integration test for the full pipeline
    - In `tests/test_rag_pipeline.py`, add `test_full_pipeline_no_exception` using real temp files
    - Call `run_pipeline` with a valid TXT file; assert `status == "completed"`, `chunk_count > 0`, `vector_count > 0`
    - _Requirements: 7.1, 11.3_

- [x] 7. Implement the Flask application and API routes
  - [x] 7.1 Implement `routes/ui.py` — the UI Blueprint
    - Define `ui_bp = Blueprint("ui", __name__)`
    - Add `GET /` route that returns `render_template("index.html")`
    - _Requirements: 8.1_

  - [x] 7.2 Implement `routes/api.py` — the API Blueprint
    - Define `api_bp = Blueprint("api", __name__)`
    - Implement `POST /api/upload`: extract `request.files.getlist("files")`; return `400` with `{"error": "No files provided in the request."}` if list is empty; call `run_pipeline_batch`; return `200` with `{"results": [...]}` shaped as specified in Design §2.3
    - Implement `GET /api/status`: read `VectorStore` metadata from disk (or return zeroes if not initialised); return `200` with `total_documents`, `supported_formats`, `documents` list (with per-doc chunk count), `total_chunks`, `total_vectors`, `vector_store_initialized`
    - Add structured `logging` to both endpoints
    - _Requirements: 7.2, 7.3, 7.4, 8.5, 8.6_

  - [x] 7.3 Implement `app.py` — the Flask application factory
    - Define `create_app(config_object=Config) -> Flask`
    - Configure logging with `basicConfig(level=INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")`
    - Call `ensure_directories(app.config)` on startup
    - Register `api_bp` with prefix `/api` and `ui_bp` with no prefix
    - Add `if __name__ == "__main__": app.run(debug=True)` guard
    - _Requirements: 9.4, Design §2.1_

- [x] 8. Implement the professional enterprise dashboard
  - [x] 8.1 Write `templates/index.html` — the single-page dashboard shell
    - Add full HTML5 boilerplate with `<meta name="viewport">` for responsiveness
    - Import `Inter` font from Google Fonts, link `static/css/dashboard.css` and `static/js/dashboard.js`
    - Build the two-panel layout: dark navy sidebar (`240px` fixed) + white/light-grey main content area
    - Sidebar nav links: Dashboard Overview, Document Upload, Project Scope, Risk Analysis, Blocker Tracking, AI Assistant — each with a `data-section` attribute
    - Add six `<section>` content panels (one per nav item), all hidden by default except Dashboard Overview
    - _Requirements: 8.1, 8.2, 8.3_

  - [x] 8.2 Build the Dashboard Overview section in `templates/index.html`
    - Four metric cards (Documents, Chunks, Vectors, Formats) with `id` attributes for JS targeting: `doc-count`, `chunk-count`, `vector-count`, `formats-list`
    - Document processing status table with columns: Filename, Type, Status (badge), Uploaded — `id="doc-table-body"` on the `<tbody>`
    - Status badge colour coding: green for `completed`, red for `failed`, amber for `pending`
    - All metric values initialised to `—` (populated by JS on load)
    - _Requirements: 8.5, 8.6_

  - [x] 8.3 Build the Document Upload section in `templates/index.html`
    - Drag-and-drop upload zone with `<input type="file" multiple accept=".pdf,.docx,.csv,.txt">`
    - Selected files list display with filename and size
    - "Upload Documents" submit button
    - Upload results area (`id="upload-results"`) for per-file success/error feedback
    - _Requirements: 8.7, 8.9_

  - [x] 8.4 Build the four placeholder sections in `templates/index.html`
    - Project Scope, Risk Analysis, Blocker Tracking, AI Assistant sections
    - Each displays: a "🚧 Coming in a Future Milestone" heading, a one-sentence description, and a "Learn More About Our Roadmap" button
    - _Requirements: 8.8_

  - [x] 8.5 Write `static/css/dashboard.css`
    - Define CSS custom properties (variables) for the full colour palette: `--navy` (`#0d1b2a`), `--navy-light` (`#1b2d42`), `--accent` (`#2563eb`), `--accent-hover` (`#1d4ed8`), `--surface` (`#f8fafc`), `--card` (`#ffffff`), `--text-dark` (`#1e293b`), `--text-muted` (`#64748b`), `--success` (`#16a34a`), `--error` (`#dc2626`), `--pending` (`#d97706`)
    - Layout: CSS Grid two-column (`240px 1fr`) on desktop, single-column with hidden sidebar on `< 768px`
    - Metric cards: CSS Grid `repeat(auto-fit, minmax(200px, 1fr))`
    - Document table: horizontal scroll wrapper for narrow viewports
    - Upload zone: dashed border, hover state, drag-over highlight
    - Responsive breakpoints: `768px` (collapse sidebar), `480px` (stack cards)
    - Minimum supported width: `320px`
    - _Requirements: 8.3, 8.4_

  - [x] 8.6 Write `static/js/dashboard.js`
    - `showSection(sectionId)`: hide all sections, unhide target section, update active nav link class
    - `loadStatus()`: `fetch("/api/status")`, populate metric card text content, call `renderDocumentTable()`
    - `renderDocumentTable(documents)`: build `<tr>` rows dynamically, apply status badge classes
    - `uploadFiles(files)`: build `FormData`, `fetch POST /api/upload`, call `renderUploadResults()`, call `loadStatus()` to refresh metrics
    - `renderUploadResults(results)`: populate `#upload-results` with per-file success/error lines
    - Drag-and-drop event handlers: `dragover`, `dragleave`, `drop` on upload zone
    - `DOMContentLoaded`: call `loadStatus()` and `showSection("dashboard-overview")`
    - Sidebar hamburger toggle for mobile viewports
    - _Requirements: 8.5, 8.6, 8.9, 8.10_

- [x] 9. Checkpoint — verify Flask app and dashboard
  - Start the Flask development server (`python app.py`) and confirm: the dashboard loads at `http://localhost:5000`, `GET /api/status` returns valid JSON, `POST /api/upload` processes a test file successfully, and dashboard metrics refresh after upload. Ensure all tests pass, ask the user if questions arise.

- [x] 10. Write automated tests
  - [x] 10.1 Write `tests/conftest.py` with shared pytest fixtures
    - `upload_folder(tmp_path)`: creates `tmp_path / "uploads"` directory
    - `vector_store_dir(tmp_path)`: creates `tmp_path / "vector_store"` directory
    - `sample_txt_path(tmp_path)`: writes a multi-paragraph TXT file to `tmp_path`
    - `sample_csv_path(tmp_path)`: writes a 3-column CSV file to `tmp_path`
    - `sample_docx_path(tmp_path)`: creates a DOCX with at least 3 paragraphs using `python-docx`
    - `sample_pdf_path(tmp_path)`: creates a minimal single-page PDF using `pypdf` or `reportlab`
    - _Requirements: 11.1, 11.2_

  - [x] 10.2 Write `tests/test_document_ingestion.py`
    - `test_extract_pdf`: assert `pdf_loader.extract_text(sample_pdf_path)` returns a non-empty string — _Requirements: 2.1_
    - `test_extract_docx`: assert `docx_loader.extract_text(sample_docx_path)` returns paragraph text — _Requirements: 2.2_
    - `test_extract_csv`: assert `csv_loader.extract_text(sample_csv_path)` returns pipe-delimited row strings — _Requirements: 2.3_
    - `test_extract_txt`: assert `txt_loader.extract_text(sample_txt_path)` returns the file content — _Requirements: 2.4_
    - `test_invalid_extension_rejected`: call `process_file` with a mock `.exe` file; assert `record["processing_status"] == "failed"` and `".exe"` in error message — _Requirements: 1.2_
    - `test_empty_pdf_fails`: call `process_file` with a mock empty PDF; assert status `"failed"` — _Requirements: 2.5_
    - `test_oversized_file_rejected`: mock a file reporting 51 MB size; assert status `"failed"` and size limit mentioned — _Requirements: 1.3_
    - `test_duplicate_filename_no_overwrite`: call `process_file` twice with same filename; assert both files exist on disk with different names (`_1` suffix) — _Requirements: 1.5_
    - `test_document_record_fields`: assert `record` contains all required keys: `document_id`, `original_filename`, `sanitised_filename`, `file_type`, `extracted_text`, `upload_timestamp`, `processing_status` — _Requirements: 3.1_

  - [x] 10.3 Write `tests/test_rag_pipeline.py` — unit tests
    - `test_chunk_non_empty_text`: assert `chunk_document` returns a non-empty list of `Chunk` dicts — _Requirements: 4.1_
    - `test_chunk_overlap`: assert adjacent chunks share `chunk_overlap` characters at their boundary — _Requirements: 4.2_
    - `test_chunk_metadata`: assert every chunk dict has `document_id`, `source_file`, `chunk_index` keys — _Requirements: 4.3_
    - `test_chunk_empty_text`: assert `chunk_document` returns `[]` on empty string without raising — _Requirements: 4.6_
    - `test_no_empty_chunks`: assert no chunk has empty or whitespace-only `text` — _Requirements: 4.5, 11.4_
    - `test_embedding_count_equals_chunk_count`: assert `len(generator.generate(chunks)) == len(chunks)` — _Requirements: 5.1, 11.5_
    - `test_embedding_dimension_consistent`: assert all vectors in a batch have identical length — _Requirements: 5.6_
    - `test_embedding_empty_input`: assert `generator.generate([])` returns `[]` without raising — _Requirements: 5.4_
    - `test_vector_store_add_and_count`: add 5 embeddings; assert `store.vector_count == 5` — _Requirements: 6.2_
    - `test_vector_store_round_trip`: add embeddings, save, load in new instance, assert `ntotal` unchanged — _Requirements: 6.7, 11.6_
    - `test_vector_store_empty_add`: add `[]`; assert `vector_count == 0` — _Requirements: 6.5_
    - `test_full_pipeline_no_exception`: run `run_pipeline` with a valid TXT fixture; assert `status == "completed"`, `chunk_count > 0`, `vector_count > 0` — _Requirements: 7.1, 11.3_

  - [ ]* 10.4 Write property tests in `tests/test_rag_pipeline.py` using `hypothesis`
    - **Property 1 — No-Empty-Chunk:** `@given(st.text(min_size=1))` → build a minimal `DocumentRecord` → call `chunk_document` → assert all chunk texts have `len(c["text"].strip()) > 0` — _Validates: Requirements 4.5, 11.4_
    - **Property 3 — Embedding Count Invariant:** `@given(st.lists(st.text(min_size=1), min_size=1, max_size=8))` → create `Chunk` list → assert `len(generator.generate(chunks)) == len(chunks)` — _Validates: Requirements 5.1, 11.5_
    - **Property 4 — Dimension Consistency:** `@given(st.lists(st.text(min_size=1), min_size=2, max_size=5))` → assert all `len(emb["vector"])` are equal — _Validates: Requirements 5.6_
    - **Property 5 — Round-Trip Persistence:** `@given(st.lists(st.text(min_size=1), min_size=1, max_size=5))` with `tmp_path` → add embeddings → `save()` → new `VectorStore` → assert `vector_count` unchanged — _Validates: Requirements 6.7, 11.6_

- [x] 11. Write README and perform final integration verification
  - [x] 11.1 Write `README.md` at the project root
    - Project description and Milestone 1 scope
    - Prerequisites and installation instructions (`pip install -r requirements.txt`)
    - Quick-start: how to run the Flask server (`python app.py`)
    - How to run all tests (`pytest tests/ -v`)
    - Environment variables reference (from `.env.example`)
    - Project folder structure overview (copy from Design §1)
    - _Requirements: Design §1_

  - [x] 11.2 Perform final integration verification
    - Run `pytest tests/ -v` and confirm all tests pass with no errors
    - Confirm `GET /api/status` returns `vector_store_initialized: true` after at least one upload
    - Confirm `POST /api/upload` returns `status: "completed"` for each supported format (PDF, DOCX, CSV, TXT)
    - Confirm `POST /api/upload` returns `status: "failed"` for an unsupported extension
    - Confirm dashboard metrics update after upload without page navigation
    - Confirm all four placeholder sections display the "Coming in a Future Milestone" panel
    - _Requirements: 7.1, 7.4, 8.5, 8.8, 8.10, 11.1, 11.2, 11.3_

- [x] 12. Final checkpoint — Ensure all tests pass
  - Run `pytest tests/ -v --tb=short` and confirm zero failures. Ensure all tests pass, ask the user if questions arise.

---

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP, but are strongly recommended for correctness confidence
- Property tests (tasks 4.2, 4.4, 4.5, 4.7, 10.4) use the `hypothesis` library and exercise universal properties from Design §Correctness Properties
- Unit tests in 10.2 and 10.3 are non-optional and must pass before the final checkpoint
- The `EmbeddingGenerator` loads a ~90 MB model on first instantiation; subsequent calls reuse the loaded model — do not re-instantiate in every test; use a `pytest` module-scoped fixture
- The `data/` directory is git-ignored; running tests in `tmp_path` fixtures keeps the test suite side-effect free
- FAISS `IndexFlatL2` performs exact (brute-force) search — appropriate for Milestone 1 volumes; can be swapped for `IndexIVFFlat` in future milestones without changing the `VectorStore` interface
- All sensitive config (API keys, model paths) must come from `.env`; never hardcode values in source files
- Each task references specific requirements for full traceability

---

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2"] },
    { "id": 1, "tasks": ["1.3", "1.4"] },
    { "id": 2, "tasks": ["2.1", "2.2", "3.1"] },
    { "id": 3, "tasks": ["3.2"] },
    { "id": 4, "tasks": ["3.3"] },
    { "id": 5, "tasks": ["4.1", "4.3"] },
    { "id": 6, "tasks": ["4.2", "4.4", "4.5", "4.6"] },
    { "id": 7, "tasks": ["4.7", "6.1"] },
    { "id": 8, "tasks": ["6.2", "7.1", "7.2"] },
    { "id": 9, "tasks": ["7.3"] },
    { "id": 10, "tasks": ["8.1"] },
    { "id": 11, "tasks": ["8.2", "8.3", "8.4", "8.5"] },
    { "id": 12, "tasks": ["8.6"] },
    { "id": 13, "tasks": ["10.1"] },
    { "id": 14, "tasks": ["10.2", "10.3"] },
    { "id": 15, "tasks": ["10.4"] },
    { "id": 16, "tasks": ["11.1", "11.2"] }
  ]
}
```
