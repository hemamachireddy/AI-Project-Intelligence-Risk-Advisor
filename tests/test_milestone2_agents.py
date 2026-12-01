"""
tests/test_milestone2_agents.py
-------------------------------
Comprehensive Milestone 1 (retrieval/preprocessing) & Milestone 2
(multi-agent + Flask dashboard integration) test suite.

Covers:
  - Sample dataset extraction across PDF, DOCX, CSV, TXT
  - Text preprocessing & RAG similarity retrieval with source traceability
  - Agent 1: ScopeAgent (structured output, explicit vs inferred, missing data)
  - Agent 2: RiskAgent (risks, severity, dependency gaps, forecast, inferred gaps)
  - Agent 3: BlockerAgent (blockers, unresolved issues, pending vs confirmed
             decisions, action items with "Not assigned"/"Not specified" guards)
  - End-to-end Flask API integration (/api/upload -> /api/status -> /api/analyze -> /api/analysis)
"""
import io
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from agents.blocker_agent import BlockerAgent, DEADLINE_NOT_SPECIFIED, NOT_ASSIGNED
from agents.risk_agent import RiskAgent
from agents.scope_agent import ScopeAgent
from agents.base_agent import NOT_SPECIFIED
from app import create_app
from pipeline.ingest_pipeline import run_pipeline_batch
from rag.preprocessing import preprocess_text
from rag.vector_store import VectorStore

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"


# ---------------------------------------------------------------------------
# Helpers & Fixtures
# ---------------------------------------------------------------------------

def _make_mock_upload(path: Path) -> MagicMock:
    mock = MagicMock()
    mock.filename = path.name
    mock.read.return_value = path.read_bytes()
    mock.seek.return_value = None
    return mock


@pytest.fixture(scope="module")
def indexed_sample_store(tmp_path_factory, embedding_generator):
    """
    Ingest all 4 sample_data files (PDF, DOCX, CSV, TXT) into an isolated
    temporary FAISS vector store once for the module's agent tests.
    """
    base = tmp_path_factory.mktemp("m2_rag")
    upload_dir = base / "uploads"
    vs_dir = base / "vector_store"
    upload_dir.mkdir()
    vs_dir.mkdir()

    config = {
        "UPLOAD_FOLDER": upload_dir,
        "VECTOR_STORE_DIR": vs_dir,
        "CHUNK_SIZE": 500,
        "CHUNK_OVERLAP": 50,
        "EMBEDDING_MODEL": "all-MiniLM-L6-v2",
    }

    sample_files = [
        _make_mock_upload(SAMPLE_DIR / "01_project_proposal.pdf"),
        _make_mock_upload(SAMPLE_DIR / "02_project_requirements.docx"),
        _make_mock_upload(SAMPLE_DIR / "03_project_tasks.csv"),
        _make_mock_upload(SAMPLE_DIR / "04_meeting_progress_update.txt"),
    ]
    results = run_pipeline_batch(sample_files, config)
    assert all(r["status"] == "completed" for r in results), f"Sample ingestion failed: {results}"
    return vs_dir


@pytest.fixture
def isolated_flask_client(tmp_path):
    """Flask test client completely isolated in tmp_path."""
    class IsolatedConfig:
        BASE_DIR = tmp_path
        UPLOAD_FOLDER = tmp_path / "uploads"
        VECTOR_STORE_DIR = tmp_path / "vector_store"
        MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024
        ALLOWED_EXTENSIONS = {"pdf", "docx", "csv", "txt"}
        EMBEDDING_MODEL = "all-MiniLM-L6-v2"
        CHUNK_SIZE = 500
        CHUNK_OVERLAP = 50
        SECRET_KEY = "test-secret"
        MAX_CONTENT_LENGTH = 50 * 1024 * 1024
        TESTING = True

    app = create_app(IsolatedConfig)
    with app.test_client() as client:
        yield client


# ---------------------------------------------------------------------------
# 1. Sample Dataset & Ingestion Tests
# ---------------------------------------------------------------------------

class TestSampleDatasetIngestion:

    def test_sample_files_exist_all_four_formats(self):
        expected = [
            "01_project_proposal.pdf",
            "02_project_requirements.docx",
            "03_project_tasks.csv",
            "04_meeting_progress_update.txt",
        ]
        for fname in expected:
            assert (SAMPLE_DIR / fname).exists(), f"Missing sample file: {fname}"

    def test_extract_all_sample_formats(self):
        from ingestion import pdf_loader, docx_loader, csv_loader, txt_loader

        pdf_text = pdf_loader.extract_text(SAMPLE_DIR / "01_project_proposal.pdf")
        docx_text = docx_loader.extract_text(SAMPLE_DIR / "02_project_requirements.docx")
        csv_text = csv_loader.extract_text(SAMPLE_DIR / "03_project_tasks.csv")
        txt_text = txt_loader.extract_text(SAMPLE_DIR / "04_meeting_progress_update.txt")

        assert "Project Phoenix" in pdf_text
        assert "CloudCRM" in docx_text
        assert "Deliverable" in docx_text  # table extraction verified
        assert "CloudCRM Webhook Integration" in csv_text
        assert "Pending decision" in txt_text

    def test_zero_byte_file_rejected(self, upload_folder):
        from ingestion.document_processor import process_file
        mock = MagicMock()
        mock.filename = "zero.txt"
        mock.read.return_value = b""
        mock.seek.return_value = None
        record = process_file(mock, upload_folder)
        assert record["processing_status"] == "failed"
        assert "empty" in record["error_message"].lower()


# ---------------------------------------------------------------------------
# 2. Preprocessing & Retrieval Tests
# ---------------------------------------------------------------------------

class TestRagRetrieval:

    def test_preprocess_normalises_line_endings_and_control_chars(self):
        raw = "Line one\r\n\r\n\r\n\r\nLine\x00 two   \rLine three"
        cleaned = preprocess_text(raw)
        assert "\r" not in cleaned
        assert "\x00" not in cleaned
        assert "\n\n\n" not in cleaned
        assert "Line one" in cleaned and "Line two" in cleaned

    def test_vector_store_similarity_retrieval_and_source_traceability(
        self, indexed_sample_store, embedding_generator
    ):
        store = VectorStore(indexed_sample_store, dimension=embedding_generator.dimension)
        assert store.vector_count > 0

        q_emb = embedding_generator.generate([{
            "document_id": "q",
            "source_file": "q",
            "chunk_index": 0,
            "text": "CloudCRM vendor sandbox credentials blocked",
        }])[0]["vector"]

        hits = store.query(q_emb, top_k=5)
        assert len(hits) > 0
        for hit in hits:
            assert "source_file" in hit
            assert "document_id" in hit
            assert "chunk_text" in hit
            assert "distance" in hit
        sources = {h["source_file"] for h in hits}
        assert any(s.endswith((".txt", ".csv", ".docx")) for s in sources)

    def test_empty_vector_store_query_returns_empty_list(self, tmp_path, embedding_generator):
        empty_dir = tmp_path / "empty_vs"
        empty_dir.mkdir()
        store = VectorStore(empty_dir, dimension=embedding_generator.dimension)
        assert store.query([0.1] * embedding_generator.dimension, top_k=5) == []


# ---------------------------------------------------------------------------
# 3. Agent 1: ScopeAgent Tests
# ---------------------------------------------------------------------------

class TestScopeAgent:

    def test_scope_agent_empty_store_safe(self, tmp_path, embedding_generator):
        empty_dir = tmp_path / "empty_scope"
        empty_dir.mkdir()
        agent = ScopeAgent(empty_dir, generator=embedding_generator)
        res = agent.run()
        assert res["status"] == "no_data"
        assert res["project_name"] == NOT_SPECIFIED
        assert res["deliverables"] == []

    def test_scope_agent_extracts_structured_fields(self, indexed_sample_store, embedding_generator):
        agent = ScopeAgent(indexed_sample_store, generator=embedding_generator)
        res = agent.run()

        assert res["status"] == "ok"
        for key in (
            "project_name", "objectives", "goals", "scope",
            "deliverables", "milestones", "timelines",
            "responsibilities", "source_documents",
        ):
            assert key in res

        assert "Phoenix" in res["project_name"]
        assert len(res["objectives"]) > 0
        assert len(res["deliverables"]) > 0
        assert len(res["milestones"]) > 0
        assert len(res["responsibilities"]) > 0
        assert len(res["source_documents"]) >= 2

        # Verify source traceability and explicit vs inferred label on every item
        for item in res["deliverables"]:
            assert item["source_document"]
            assert item["information_type"] in ("explicit", "inferred")
            assert item["evidence"]


# ---------------------------------------------------------------------------
# 4. Agent 2: RiskAgent Tests
# ---------------------------------------------------------------------------

class TestRiskAgent:

    def test_risk_agent_empty_store_safe(self, tmp_path, embedding_generator):
        empty_dir = tmp_path / "empty_risk"
        empty_dir.mkdir()
        agent = RiskAgent(empty_dir, generator=embedding_generator)
        res = agent.run()
        assert res["status"] == "no_data"
        assert res["identified_risks"] == []

    def test_risk_agent_extracts_risks_gaps_and_forecast(
        self, indexed_sample_store, embedding_generator
    ):
        agent = RiskAgent(indexed_sample_store, generator=embedding_generator)
        res = agent.run()

        assert res["status"] == "ok"
        assert len(res["identified_risks"]) > 0
        assert len(res["dependency_gaps"]) > 0
        assert len(res["recommendations"]) > 0

        for r in res["identified_risks"]:
            for field in (
                "risk_title", "description", "category", "severity",
                "likelihood", "impact", "evidence", "source_document", "mitigation",
            ):
                assert r.get(field), f"Missing risk field '{field}' in {r}"
            assert r["severity"] in ("High", "Medium", "Low")
            assert r["likelihood"] in ("High", "Medium", "Low")

        forecast = res["delivery_forecast"]
        assert forecast["status"] in ("At Risk", "Needs Attention", "On Track", "Insufficient Evidence")
        assert isinstance(forecast["challenges"], list)
        assert isinstance(forecast["explanation"], str) and len(forecast["explanation"]) > 0


# ---------------------------------------------------------------------------
# 5. Agent 3: BlockerAgent Tests
# ---------------------------------------------------------------------------

class TestBlockerAgent:

    def test_blocker_agent_empty_store_safe(self, tmp_path, embedding_generator):
        empty_dir = tmp_path / "empty_blocker"
        empty_dir.mkdir()
        agent = BlockerAgent(empty_dir, generator=embedding_generator)
        res = agent.run()
        assert res["status"] == "no_data"
        assert res["blockers"] == []
        assert res["action_items"] == []

    def test_blocker_agent_extracts_blockers_decisions_and_actions(
        self, indexed_sample_store, embedding_generator
    ):
        agent = BlockerAgent(indexed_sample_store, generator=embedding_generator)
        res = agent.run()

        assert res["status"] == "ok"
        assert len(res["blockers"]) > 0
        assert len(res["unresolved_issues"]) > 0
        assert len(res["pending_decisions"]) > 0
        assert len(res["confirmed_decisions"]) > 0
        assert len(res["action_items"]) > 0
        assert len(res["recommended_next_actions"]) > 0

        # Ensure pending vs confirmed decisions are kept distinct
        pending_texts = {d["description"] for d in res["pending_decisions"]}
        confirmed_texts = {d["description"] for d in res["confirmed_decisions"]}
        assert pending_texts.isdisjoint(confirmed_texts)

        # Verify action item schema and missing-field guard ("Not assigned" / "Not specified")
        assigned_vals = set()
        deadline_vals = set()
        for item in res["action_items"]:
            for field in ("description", "assigned_to", "deadline", "priority", "status", "source_document"):
                assert item.get(field), f"Missing action item field '{field}'"
            assigned_vals.add(item["assigned_to"])
            deadline_vals.add(item["deadline"])

        assert NOT_ASSIGNED in assigned_vals, "Unassigned action items must show 'Not assigned'"
        assert DEADLINE_NOT_SPECIFIED in deadline_vals, "Missing deadlines must show 'Not specified'"


# ---------------------------------------------------------------------------
# 6. Flask Integration Tests
# ---------------------------------------------------------------------------

class TestFlaskIntegration:

    def test_dashboard_homepage_loads(self, isolated_flask_client):
        resp = isolated_flask_client.get("/")
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)
        assert "AI Project Intelligence" in html
        assert "Analyze Project" in html

    def test_analyze_before_upload_returns_no_data(self, isolated_flask_client):
        resp = isolated_flask_client.post("/api/analyze")
        assert resp.status_code == 400
        data = resp.get_json()
        assert data["status"] == "no_data"

    def test_end_to_end_upload_and_analyze_workflow(self, isolated_flask_client):
        file_names = [
            "01_project_proposal.pdf",
            "02_project_requirements.docx",
            "03_project_tasks.csv",
            "04_meeting_progress_update.txt",
        ]
        form_files = [
            (io.BytesIO((SAMPLE_DIR / name).read_bytes()), name)
            for name in file_names
        ]

        upload_resp = isolated_flask_client.post(
            "/api/upload",
            data={"files": form_files},
            content_type="multipart/form-data",
        )
        assert upload_resp.status_code == 200
        upload_data = upload_resp.get_json()
        assert len(upload_data["results"]) == 4
        assert all(r["status"] == "completed" for r in upload_data["results"])

        status_resp = isolated_flask_client.get("/api/status")
        assert status_resp.status_code == 200
        status_data = status_resp.get_json()
        assert status_data["total_documents"] == 4
        assert status_data["total_chunks"] > 0
        assert status_data["total_vectors"] > 0

        analyze_resp = isolated_flask_client.post("/api/analyze")
        assert analyze_resp.status_code == 200
        analysis = analyze_resp.get_json()
        assert analysis["status"] == "ok"
        assert "Phoenix" in analysis["scope"]["project_name"]
        assert len(analysis["risks"]["identified_risks"]) > 0
        assert len(analysis["blockers"]["action_items"]) > 0

        # Verify GET /api/analysis returns persisted results
        cached_resp = isolated_flask_client.get("/api/analysis")
        assert cached_resp.status_code == 200
        cached = cached_resp.get_json()
        assert cached["status"] == "ok"
        assert cached["scope"]["project_name"] == analysis["scope"]["project_name"]
