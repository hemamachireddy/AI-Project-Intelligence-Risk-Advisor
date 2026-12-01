"""
ingestion/csv_loader.py
-----------------------
Extracts text from CSV files using pandas, converting each row into a
human-readable key=value string.

Each row is formatted as::

    col1=val1 | col2=val2 | col3=val3

This representation is deliberately verbose so that an embedding model
can understand the relationship between column names and cell values
without needing to know the original CSV structure.

Exceptions from pandas (e.g. ``pandas.errors.ParserError`` for
malformed CSVs, ``FileNotFoundError``) propagate freely to the caller
(document_processor.py), which handles them.
"""

from pathlib import Path

import pandas as pd


def extract_text(file_path: Path) -> str:
    """Extract and return a text representation of a CSV file.

    Each row in the CSV is converted to a pipe-delimited string of
    ``column=value`` pairs.  Rows are then joined with newlines.

    Parameters
    ----------
    file_path : Path
        Absolute or relative path to the CSV file.

    Returns
    -------
    str
        One line per CSV data row, formatted as
        ``"col1=val1 | col2=val2 | ..."``.
        Returns an empty string when the CSV has no data rows.

    Raises
    ------
    Exception
        Any exception raised by pandas propagates without being caught
        here.
    """
    df = pd.read_csv(file_path)
    rows = []
    for _, row in df.iterrows():
        row_str = " | ".join(f"{col}={val}" for col, val in row.items())
        rows.append(row_str)
    return "\n".join(rows)
