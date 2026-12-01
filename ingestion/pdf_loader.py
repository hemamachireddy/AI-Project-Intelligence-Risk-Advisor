"""
ingestion/pdf_loader.py
-----------------------
Extracts plain text from PDF files using the pypdf library.

Each page's text is extracted and joined with newlines to form a single
string. If a page yields no extractable text (e.g. scanned image pages),
it contributes an empty string — no exception is raised for that case.

Exceptions from pypdf (e.g. encrypted files, corrupt PDFs) propagate
freely to the caller (document_processor.py), which handles them.
"""

from pathlib import Path

import pypdf


def extract_text(file_path: Path) -> str:
    """Extract and return all text from a PDF file.

    Parameters
    ----------
    file_path : Path
        Absolute or relative path to the PDF file.

    Returns
    -------
    str
        The concatenated text of every page, separated by newlines.
        Pages with no extractable text contribute an empty string.

    Raises
    ------
    Exception
        Any exception raised by pypdf (e.g. ``pypdf.errors.PdfReadError``
        for corrupt files, ``FileNotFoundError`` if the path does not
        exist) propagates without being caught here.
    """
    reader = pypdf.PdfReader(str(file_path))
    pages = []
    for page in reader.pages:
        page_text = page.extract_text() or ""
        pages.append(page_text)
    return "\n".join(pages)
