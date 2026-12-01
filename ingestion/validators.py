# ingestion/validators.py
"""
File validation utilities for the document ingestion module.

These functions are intentionally self-contained — they can be imported
independently without needing a running Flask app or any other module.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
ALLOWED_EXTENSIONS: set[str] = {"pdf", "docx", "csv", "txt"}
MAX_SIZE_BYTES: int = 50 * 1024 * 1024  # 50 MB


# ---------------------------------------------------------------------------
# Validators
# ---------------------------------------------------------------------------

def validate_extension(filename: str) -> tuple[bool, str]:
    """
    Check whether *filename* has an allowed file extension.

    Parameters
    ----------
    filename : str
        The original filename as supplied by the user (e.g. "report.pdf").

    Returns
    -------
    tuple[bool, str]
        ``(True, "")`` when the extension is allowed.
        ``(False, descriptive_error_message)`` when it is not.
    """
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in ALLOWED_EXTENSIONS:
        return (
            False,
            f"Unsupported file extension '.{ext}' in '{filename}'. "
            f"Accepted: pdf, docx, csv, txt.",
        )
    return True, ""


def validate_size(file_size_bytes: int, filename: str) -> tuple[bool, str]:
    """
    Check whether *file_size_bytes* is within the 50 MB upload limit.

    Parameters
    ----------
    file_size_bytes : int
        Size of the file in bytes.
    filename : str
        The original filename — used only to build a human-readable error.

    Returns
    -------
    tuple[bool, str]
        ``(True, "")`` when the file is within the size limit.
        ``(False, descriptive_error_message)`` when it exceeds the limit.
    """
    if file_size_bytes > MAX_SIZE_BYTES:
        mb = file_size_bytes / (1024 * 1024)
        return (
            False,
            f"File '{filename}' is {mb:.1f} MB, which exceeds the 50 MB limit.",
        )
    return True, ""
