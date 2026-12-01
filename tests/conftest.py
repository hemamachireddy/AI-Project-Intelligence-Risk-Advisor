"""
tests/conftest.py
-----------------
Shared pytest fixtures for the test suite.

Important notes:
- The EmbeddingGenerator fixture is module-scoped because loading the
  ~90 MB sentence-transformers model is expensive. It is loaded once
  and shared across all tests that need it.
- All file fixtures use tmp_path to stay side-effect free.
"""
import io
import pytest
from pathlib import Path


# ---------------------------------------------------------------------------
# Directory fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def upload_folder(tmp_path):
    """Create and return a temporary uploads directory."""
    folder = tmp_path / "uploads"
    folder.mkdir()
    return folder


@pytest.fixture
def vector_store_dir(tmp_path):
    """Create and return a temporary vector store directory."""
    folder = tmp_path / "vector_store"
    folder.mkdir()
    return folder


# ---------------------------------------------------------------------------
# Sample file fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_txt_path(tmp_path):
    """Write a multi-paragraph TXT file and return its path."""
    content = (
        "Project Alpha is entering its second phase.\n\n"
        "Phase 2 focuses on risk mitigation and resource allocation.\n\n"
        "Key deliverables include the technical specification document, "
        "the updated project schedule, and stakeholder sign-off.\n\n"
        "The team has identified three critical blockers that need "
        "immediate attention before the sprint review.\n\n"
        "Risk assessment indicates medium probability of schedule slippage "
        "due to external vendor dependencies.\n"
    )
    path = tmp_path / "sample.txt"
    path.write_text(content, encoding="utf-8")
    return path


@pytest.fixture
def sample_csv_path(tmp_path):
    """Write a 3-column CSV file and return its path."""
    content = (
        "task_id,task_name,status\n"
        "T001,Requirements Gathering,completed\n"
        "T002,System Design,in_progress\n"
        "T003,Implementation,not_started\n"
        "T004,Testing,not_started\n"
        "T005,Deployment,not_started\n"
    )
    path = tmp_path / "sample.csv"
    path.write_text(content, encoding="utf-8")
    return path


@pytest.fixture
def sample_docx_path(tmp_path):
    """Create a DOCX with 4 paragraphs using python-docx."""
    import docx as python_docx
    doc = python_docx.Document()
    doc.add_paragraph("Project Status Report — Q3 2025")
    doc.add_paragraph("This document summarises progress against project milestones.")
    doc.add_paragraph("Three out of five deliverables have been completed on schedule.")
    doc.add_paragraph("The remaining two deliverables are on track for completion next sprint.")
    path = tmp_path / "sample.docx"
    doc.save(str(path))
    return path


@pytest.fixture
def sample_pdf_path(tmp_path):
    """
    Create a minimal single-page PDF using pypdf's PdfWriter.
    Uses a text annotation as a fallback since PdfWriter doesn't
    natively add readable text pages in older API versions.
    Falls back to reportlab if available, otherwise uses a pre-built
    minimal PDF bytes.
    """
    path = tmp_path / "sample.pdf"

    # Try reportlab first (most reliable for text extraction)
    try:
        from reportlab.pdfgen import canvas as rl_canvas
        c = rl_canvas.Canvas(str(path))
        c.drawString(72, 720, "Project Risk Analysis Report")
        c.drawString(72, 700, "Risk Level: Medium")
        c.drawString(72, 680, "Mitigation plan is in progress.")
        c.save()
        return path
    except ImportError:
        pass

    # Fallback: minimal valid PDF with extractable text
    # This is a hand-crafted minimal PDF with one text stream
    minimal_pdf = b"""%PDF-1.4
1 0 obj<</Type /Catalog /Pages 2 0 R>>endobj
2 0 obj<</Type /Pages /Kids[3 0 R] /Count 1>>endobj
3 0 obj<</Type /Page /Parent 2 0 R /MediaBox[0 0 612 792]
/Contents 4 0 R /Resources<</Font<</F1 5 0 R>>>>>>endobj
4 0 obj<</Length 44>>
stream
BT /F1 12 Tf 72 720 Td (Project Report) Tj ET
endstream
endobj
5 0 obj<</Type /Font /Subtype /Type1 /BaseFont /Helvetica>>endobj
xref
0 6
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000266 00000 n 
0000000360 00000 n 
trailer<</Size 6 /Root 1 0 R>>
startxref
441
%%EOF"""
    path.write_bytes(minimal_pdf)
    return path


# ---------------------------------------------------------------------------
# Module-scoped EmbeddingGenerator fixture
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def embedding_generator():
    """
    Load the EmbeddingGenerator once per test module.
    Loading the model (~90 MB) is expensive; reuse across all tests.
    """
    from rag.embeddings import EmbeddingGenerator
    return EmbeddingGenerator()


# ---------------------------------------------------------------------------
# Flask test client fixture
# ---------------------------------------------------------------------------

@pytest.fixture
def flask_client():
    """Return a Flask test client with a test configuration."""
    import os
    from app import create_app

    class TestConfig:
        BASE_DIR         = Path(r'c:\INFOSYS PROJECT')
        UPLOAD_FOLDER    = Path(r'c:\INFOSYS PROJECT\data\test_uploads')
        VECTOR_STORE_DIR = Path(r'c:\INFOSYS PROJECT\data\test_vector_store')
        MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024
        ALLOWED_EXTENSIONS  = {"pdf", "docx", "csv", "txt"}
        EMBEDDING_MODEL  = "all-MiniLM-L6-v2"
        CHUNK_SIZE       = 500
        CHUNK_OVERLAP    = 50
        SECRET_KEY       = "test-secret-key"
        MAX_CONTENT_LENGTH = 50 * 1024 * 1024
        TESTING          = True

    app = create_app(TestConfig)
    with app.test_client() as client:
        yield client
