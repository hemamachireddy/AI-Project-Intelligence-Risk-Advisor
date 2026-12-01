"""
ingestion/docx_loader.py
------------------------
Extracts plain text from Microsoft Word DOCX files using python-docx.

Only non-empty paragraphs are included in the output — paragraphs whose
text consists entirely of whitespace are silently skipped. This prevents
the output from being padded with blank lines from decorative or
structural empty paragraphs common in Word documents.

Exceptions from python-docx (e.g. ``PackageNotFoundError`` for
corrupt/invalid DOCX files, ``FileNotFoundError``) propagate freely to
the caller (document_processor.py), which handles them.
"""

from pathlib import Path

import docx


def extract_text(file_path: Path) -> str:
    """Extract and return all paragraph and table text from a DOCX file.

    Parameters
    ----------
    file_path : Path
        Absolute or relative path to the DOCX file.

    Returns
    -------
    str
        Non-empty paragraph and table-row texts joined by newlines.
        An empty string is returned when the document contains no
        non-whitespace text.

    Raises
    ------
    Exception
        Any exception raised by python-docx propagates without being
        caught here.
    """
    doc = docx.Document(str(file_path))
    parts = [para.text.strip() for para in doc.paragraphs if para.text.strip()]

    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))

    return "\n".join(parts)
