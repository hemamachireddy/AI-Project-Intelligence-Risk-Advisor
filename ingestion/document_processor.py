"""
ingestion/document_processor.py
--------------------------------
Orchestrates the full ingestion workflow for a single uploaded file:

  1. Validate file extension and byte-size (via validators.py).
  2. Sanitise the filename with Werkzeug's ``secure_filename``, resolve
     any naming collision with ``_unique_path()``, and write bytes to disk.
  3. Dispatch to the appropriate format-specific loader via ``LOADER_MAP``,
     capture extracted text, and build a ``DocumentRecord``.

A ``DocumentRecord`` is returned in every code path — validation failures,
loader exceptions, and empty-text results all produce a record with
``processing_status == "failed"`` and a descriptive ``error_message``.
No exceptions escape this module to the caller.
"""

import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from .validators import validate_extension, validate_size
from . import pdf_loader, docx_loader, csv_loader, txt_loader
from models import DocumentRecord

# ---------------------------------------------------------------------------
# Module-level logger
# ---------------------------------------------------------------------------
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Loader dispatch table
# ---------------------------------------------------------------------------
LOADER_MAP = {
    "pdf":  pdf_loader.extract_text,
    "docx": docx_loader.extract_text,
    "csv":  csv_loader.extract_text,
    "txt":  txt_loader.extract_text,
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def process_file(file: FileStorage, upload_folder: Path) -> DocumentRecord:
    """
    Full ingestion for one uploaded file.

    Parameters
    ----------
    file : FileStorage
        The Werkzeug ``FileStorage`` object from the Flask request.
    upload_folder : Path
        Directory where the sanitised file will be saved.

    Returns
    -------
    DocumentRecord
        Always returned — never raises.  Check ``processing_status`` for
        ``"completed"`` or ``"failed"``.
    """
    original_name = file.filename or "unknown"
    timestamp     = datetime.now(timezone.utc).isoformat()
    doc_id        = uuid.uuid4().hex[:8]  # Short, human-readable unique ID

    # ------------------------------------------------------------------
    # Step 1 — Validate extension
    # ------------------------------------------------------------------
    ok, err = validate_extension(original_name)
    if not ok:
        logger.warning("Extension validation failed for '%s': %s", original_name, err)
        return _failed_record(doc_id, original_name, timestamp, err)

    # Read bytes once; reset stream so it can be saved below
    file_bytes = file.read()
    file.seek(0)

    if len(file_bytes) == 0:
        err = f"File '{original_name}' is empty (0 bytes)."
        logger.warning("Empty file rejected: '%s'", original_name)
        return _failed_record(doc_id, original_name, timestamp, err)

    # ------------------------------------------------------------------
    # Step 1 (cont.) — Validate size
    # ------------------------------------------------------------------
    ok, err = validate_size(len(file_bytes), original_name)
    if not ok:
        logger.warning("Size validation failed for '%s': %s", original_name, err)
        return _failed_record(doc_id, original_name, timestamp, err)

    # ------------------------------------------------------------------
    # Step 2 — Sanitise filename and persist to disk
    # ------------------------------------------------------------------
    ext       = Path(original_name).suffix.lower().lstrip(".")
    safe_name = secure_filename(original_name)
    save_path = _unique_path(upload_folder, safe_name)
    save_path.write_bytes(file_bytes)
    logger.info("Saved '%s' → '%s'", original_name, save_path)

    # ------------------------------------------------------------------
    # Step 3 — Extract text via the appropriate loader
    # ------------------------------------------------------------------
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
            record["error_message"]     = (
                f"Document '{original_name}' yielded no extractable text."
            )
            logger.warning(
                "Empty text extracted from '%s' (doc_id=%s)",
                original_name, doc_id,
            )
        else:
            record["extracted_text"]    = text
            record["processing_status"] = "completed"
            logger.info(
                "Successfully extracted %d characters from '%s' (doc_id=%s)",
                len(text), original_name, doc_id,
            )

    except Exception as exc:
        record["processing_status"] = "failed"
        record["error_message"]     = (
            f"Extraction failed for '{original_name}': {exc}"
        )
        logger.error(
            "Extraction failed for '%s' (doc_id=%s)",
            original_name, doc_id,
            exc_info=True,
        )

    return record


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _failed_record(
    doc_id: str,
    filename: str,
    timestamp: str,
    error: str,
) -> DocumentRecord:
    """Return a minimal ``DocumentRecord`` with ``processing_status = "failed"``."""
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
    Return a ``Path`` inside *folder* that does not yet exist.

    If ``report.pdf`` already exists, tries ``report_1.pdf``,
    ``report_2.pdf``, … until a free slot is found.

    This prevents silent overwrites of previously uploaded files
    (Requirement 1.5).
    """
    target = folder / filename
    if not target.exists():
        return target

    stem    = Path(filename).stem
    suffix  = Path(filename).suffix
    counter = 1
    while True:
        candidate = folder / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1
