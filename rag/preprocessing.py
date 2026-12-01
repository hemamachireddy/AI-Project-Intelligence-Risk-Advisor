"""
rag/preprocessing.py
--------------------
Text preprocessing utilities applied after document extraction and
before text chunking.

Normalizes line endings, removes non-printable control characters, and
cleans excessive whitespace while preserving paragraph boundaries and
meaningful structure.
"""

import re


def preprocess_text(text: str) -> str:
    """
    Clean and normalize extracted document text prior to chunking.

    - Converts Windows/Mac line endings (\\r\\n, \\r) to \\n.
    - Strips non-printable control characters (preserving \\n and \\t).
    - Collapses runs of 3 or more newlines into a double newline (\\n\\n).
    - Trims trailing whitespace on each line.
    - Returns "" if the resulting text contains no non-whitespace characters.
    """
    if not text or not text.strip():
        return ""

    # Normalize line endings
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")

    # Remove control characters except newline and tab
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", cleaned)

    # Strip trailing whitespace on each line while preserving line breaks
    lines = [line.rstrip() for line in cleaned.split("\n")]
    cleaned = "\n".join(lines)

    # Collapse 3+ consecutive newlines into 2 newlines
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

    if not cleaned.strip():
        return ""

    return cleaned
