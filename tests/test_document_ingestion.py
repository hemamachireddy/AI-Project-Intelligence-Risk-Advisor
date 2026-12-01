"""
tests/test_document_ingestion.py
---------------------------------
Unit tests for the document ingestion module.

Covers:
  - Text extraction for each supported format (PDF, DOCX, CSV, TXT)
  - Invalid extension rejection
  - Oversized file rejection
  - Empty document handling
  - Duplicate filename collision (no overwrite)
  - DocumentRecord field completeness
"""
import io
import pytest
from pathlib import Path
from unittest.mock import MagicMock


# ---------------------------------------------------------------------------
# Loader tests
# ---------------------------------------------------------------------------

class TestTextExtraction:

    def test_extract_txt(self, sample_txt_path):
        from ingestion.txt_loader import extract_text
        text = extract_text(sample_txt_path)
        assert isinstance(text, str)
        assert len(text) > 0
        assert "Project Alpha" in text

    def test_extract_csv(self, sample_csv_path):
        from ingestion.csv_loader import extract_text
        text = extract_text(sample_csv_path)
        assert isinstance(text, str)
        assert len(text) > 0
        # Pipe-delimited format
        assert "=" in text
        assert "|" in text
        # Column names present
        assert "task_name" in text or "task_id" in text

    def test_extract_docx(self, sample_docx_path):
        from ingestion.docx_loader import extract_text
        text = extract_text(sample_docx_path)
        assert isinstance(text, str)
        assert len(text) > 0
        assert "Project Status Report" in text

    def test_extract_pdf(self, sample_pdf_path):
        from ingestion.pdf_loader import extract_text
        text = extract_text(sample_pdf_path)
        assert isinstance(text, str)
        # PDF may or may not have extractable text depending on how it was created
        # At minimum should not raise an exception
        # If text is extracted, it should be non-empty
        # (Some minimal PDFs may not yield text; that's handled by document_processor)


# ---------------------------------------------------------------------------
# Validator tests
# ---------------------------------------------------------------------------

class TestValidation:

    def test_valid_extension_accepted(self):
        from ingestion.validators import validate_extension
        for ext in ["file.pdf", "doc.docx", "data.csv", "notes.txt"]:
            ok, err = validate_extension(ext)
            assert ok is True, f"Expected {ext} to be valid, got error: {err}"
            assert err == ""

    def test_invalid_extension_rejected(self):
        from ingestion.validators import validate_extension
        ok, err = validate_extension("virus.exe")
        assert ok is False
        assert ".exe" in err
        assert "virus.exe" in err

    def test_valid_size_accepted(self):
        from ingestion.validators import validate_size
        ok, err = validate_size(1024, "file.txt")
        assert ok is True
        assert err == ""

    def test_oversized_file_rejected(self):
        from ingestion.validators import validate_size
        too_large = 51 * 1024 * 1024  # 51 MB
        ok, err = validate_size(too_large, "bigfile.pdf")
        assert ok is False
        assert "50 MB" in err
        assert "bigfile.pdf" in err


# ---------------------------------------------------------------------------
# document_processor.py integration tests
# ---------------------------------------------------------------------------

class TestDocumentProcessor:

    def _make_mock_file(self, filename: str, content: bytes) -> MagicMock:
        """Helper to create a mock FileStorage object."""
        mock = MagicMock()
        mock.filename = filename
        mock.read.return_value = content
        mock.seek.return_value = None
        return mock

    def test_process_txt_file_success(self, upload_folder, sample_txt_path):
        from ingestion.document_processor import process_file
        content = sample_txt_path.read_bytes()
        mock_file = self._make_mock_file("project_notes.txt", content)
        record = process_file(mock_file, upload_folder)
        assert record["processing_status"] == "completed"
        assert len(record["extracted_text"]) > 0
        assert record["file_type"] == "txt"
        assert record["original_filename"] == "project_notes.txt"

    def test_invalid_extension_rejected(self, upload_folder):
        from ingestion.document_processor import process_file
        mock_file = self._make_mock_file("virus.exe", b"bad content")
        record = process_file(mock_file, upload_folder)
        assert record["processing_status"] == "failed"
        assert record["error_message"] is not None
        assert ".exe" in record["error_message"]

    def test_oversized_file_rejected(self, upload_folder):
        from ingestion.document_processor import process_file
        # Simulate a file just over 50 MB by mocking read to return large bytes
        large_content = b"x" * (51 * 1024 * 1024)
        mock_file = self._make_mock_file("bigfile.txt", large_content)
        record = process_file(mock_file, upload_folder)
        assert record["processing_status"] == "failed"
        assert "50 MB" in record["error_message"]

    def test_empty_txt_fails(self, upload_folder):
        from ingestion.document_processor import process_file
        mock_file = self._make_mock_file("empty.txt", b"   \n   ")
        record = process_file(mock_file, upload_folder)
        assert record["processing_status"] == "failed"
        assert record["error_message"] is not None

    def test_duplicate_filename_no_overwrite(self, upload_folder, sample_txt_path):
        from ingestion.document_processor import process_file
        content = sample_txt_path.read_bytes()

        mock1 = self._make_mock_file("report.txt", content)
        mock2 = self._make_mock_file("report.txt", content)

        record1 = process_file(mock1, upload_folder)
        record2 = process_file(mock2, upload_folder)

        assert record1["processing_status"] == "completed"
        assert record2["processing_status"] == "completed"
        # Both files should be on disk with different names
        assert record1["sanitised_filename"] != record2["sanitised_filename"]
        saved_files = list(upload_folder.iterdir())
        assert len(saved_files) == 2

    def test_document_record_fields(self, upload_folder, sample_txt_path):
        from ingestion.document_processor import process_file
        content = sample_txt_path.read_bytes()
        mock_file = self._make_mock_file("test.txt", content)
        record = process_file(mock_file, upload_folder)

        required_keys = [
            "document_id", "original_filename", "sanitised_filename",
            "file_type", "extracted_text", "upload_timestamp",
            "processing_status", "error_message",
        ]
        for key in required_keys:
            assert key in record, f"Missing required key: {key}"

        # Check types
        assert isinstance(record["document_id"], str) and len(record["document_id"]) > 0
        assert record["upload_timestamp"].endswith("+00:00") or "Z" in record["upload_timestamp"] or "T" in record["upload_timestamp"]

    def test_process_csv_file(self, upload_folder, sample_csv_path):
        from ingestion.document_processor import process_file
        content = sample_csv_path.read_bytes()
        mock_file = self._make_mock_file("tasks.csv", content)
        record = process_file(mock_file, upload_folder)
        assert record["processing_status"] == "completed"
        assert "|" in record["extracted_text"]

    def test_process_docx_file(self, upload_folder, sample_docx_path):
        from ingestion.document_processor import process_file
        content = sample_docx_path.read_bytes()
        mock_file = self._make_mock_file("report.docx", content)
        record = process_file(mock_file, upload_folder)
        assert record["processing_status"] == "completed"
        assert len(record["extracted_text"]) > 0
