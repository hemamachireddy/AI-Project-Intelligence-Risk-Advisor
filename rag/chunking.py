# rag/chunking.py
from typing import List
from models import DocumentRecord, Chunk
from rag.preprocessing import preprocess_text


def chunk_document(
    record: DocumentRecord,
    chunk_size: int = 500,
    chunk_overlap: int = 50,
) -> List[Chunk]:
    """
    Preprocesses and splits the extracted_text in a DocumentRecord into
    overlapping Chunks.

    - Applies text preprocessing (newline/control-char normalization).
    - Returns [] immediately when extracted_text is empty or whitespace-only.
    - Uses sliding window: advance by (chunk_size - chunk_overlap) each iteration.
    - Skips whitespace-only segments.
    - Attaches document_id, source_file (original_filename), and zero-based
      chunk_index to every Chunk.

    Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7
    """
    raw_text = record.get("extracted_text", "")
    text = preprocess_text(raw_text)
    if not text:
        return []

    doc_id = record["document_id"]
    source_file = record["original_filename"]
    step = chunk_size - chunk_overlap  # How far we advance each iteration
    chunks: List[Chunk] = []
    index = 0
    pos = 0

    while pos < len(text):
        segment = text[pos : pos + chunk_size]
        if segment.strip():  # Skip whitespace-only segments
            chunks.append({
                "document_id": doc_id,
                "source_file": source_file,
                "chunk_index": index,
                "text": segment,
            })
            index += 1
        pos += step

    return chunks
