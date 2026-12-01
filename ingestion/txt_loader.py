"""
ingestion/txt_loader.py
-----------------------
Extracts text from plain-text files by reading them as UTF-8.

This is the simplest loader: the file content is returned as-is without
any parsing or transformation.  UTF-8 is used consistently across the
application; files encoded in other charsets (Latin-1, Windows-1252,
etc.) will raise a ``UnicodeDecodeError``, which propagates freely to
the caller (document_processor.py).

A ``FileNotFoundError`` is also raised (and not caught here) if
``file_path`` does not exist.
"""

from pathlib import Path


def extract_text(file_path: Path) -> str:
    """Read and return the full content of a plain-text file.

    Parameters
    ----------
    file_path : Path
        Absolute or relative path to the text file.

    Returns
    -------
    str
        The complete file content decoded as UTF-8.

    Raises
    ------
    FileNotFoundError
        If ``file_path`` does not exist.
    UnicodeDecodeError
        If the file is not valid UTF-8.
    """
    return file_path.read_text(encoding="utf-8")
