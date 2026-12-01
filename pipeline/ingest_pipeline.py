"""
pipeline/ingest_pipeline.py
----------------------------
End-to-end pipeline orchestration for document ingestion.

Chains together:
  document_processor → chunking → EmbeddingGenerator → VectorStore

Exposes:
  ensure_directories(config) → None
  run_pipeline(file, config) → dict
  run_pipeline_batch(files, config) → list[dict]

Requirements: 7.1, 7.2, 7.3, 7.4
"""

import logging
from pathlib import Path

from werkzeug.datastructures import FileStorage

from ingestion.document_processor import process_file
from rag.chunking import chunk_document
from rag.embeddings import EmbeddingGenerator
from rag.vector_store import VectorStore

logger = logging.getLogger(__name__)


def ensure_directories(config) -> None:
    """
    Create UPLOAD_FOLDER and VECTOR_STORE_DIR if they don't exist.
    Safe to call when directories already exist (exist_ok=True).
    Requirement 9.4
    """
    Path(config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(config["VECTOR_STORE_DIR"]).mkdir(parents=True, exist_ok=True)
    logger.info("Ensured directories: %s, %s",
                config["UPLOAD_FOLDER"], config["VECTOR_STORE_DIR"])


def run_pipeline(
    file: FileStorage,
    config,
    generator: EmbeddingGenerator = None,
    store: VectorStore = None,
) -> dict:
    """
    Run the full ingestion pipeline for a single file.

    Parameters
    ----------
    file      : FileStorage from Flask request
    config    : Flask app.config (dict-like) with UPLOAD_FOLDER,
                VECTOR_STORE_DIR, CHUNK_SIZE, CHUNK_OVERLAP
    generator : Optional pre-instantiated EmbeddingGenerator (for batch reuse)
    store     : Optional pre-instantiated VectorStore (for batch reuse)

    Returns
    -------
    dict with keys: document_id, filename, status, chunk_count,
                    vector_count, error (optional)

    Requirements: 7.1, 7.2, 7.3
    """
    upload_folder    = Path(config["UPLOAD_FOLDER"])
    vector_store_dir = Path(config["VECTOR_STORE_DIR"])
    chunk_size       = int(config.get("CHUNK_SIZE", 500))
    chunk_overlap    = int(config.get("CHUNK_OVERLAP", 50))
    embedding_model  = config.get("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

    filename = file.filename or "unknown"

    try:
        # Stage 1: Ingest (validate + save + extract text)
        record = process_file(file, upload_folder)
        if record["processing_status"] == "failed":
            return {
                "document_id": record["document_id"],
                "filename":    filename,
                "status":      "failed",
                "chunk_count": 0,
                "vector_count": 0,
                "error":       record["error_message"],
            }

        # Stage 2: Chunk
        chunks = chunk_document(record, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        if not chunks:
            return {
                "document_id": record["document_id"],
                "filename":    filename,
                "status":      "failed",
                "chunk_count": 0,
                "vector_count": 0,
                "error":       "No chunks produced from document.",
            }

        # Stage 3: Embed
        if generator is None:
            generator = EmbeddingGenerator(model_name=embedding_model)
        embeddings = generator.generate(chunks)

        # Stage 4: Index
        owns_store = store is None
        if store is None:
            store = VectorStore(vector_store_dir, dimension=generator.dimension)
        store.add(embeddings)
        if owns_store:
            store.save()

        logger.info(
            "Pipeline complete for '%s': %d chunks, %d vectors",
            filename, len(chunks), store.vector_count,
        )
        return {
            "document_id": record["document_id"],
            "filename":    filename,
            "status":      "completed",
            "chunk_count": len(chunks),
            "vector_count": store.vector_count,
        }

    except Exception as exc:
        logger.error("Pipeline failed for '%s': %s", filename, exc, exc_info=True)
        return {
            "document_id": None,
            "filename":    filename,
            "status":      "failed",
            "chunk_count": 0,
            "vector_count": 0,
            "error":       f"Pipeline error: {exc}",
        }


def run_pipeline_batch(files: list, config) -> list:
    """
    Run the ingestion pipeline for multiple files independently.

    A failure in one file does NOT prevent processing of others.
    EmbeddingGenerator and VectorStore are instantiated once and
    shared across all files in the batch.

    Requirements: 7.4
    """
    if not files:
        return []

    upload_folder    = Path(config["UPLOAD_FOLDER"])
    vector_store_dir = Path(config["VECTOR_STORE_DIR"])
    embedding_model  = config.get("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

    # Instantiate shared resources once
    try:
        generator = EmbeddingGenerator(model_name=embedding_model)
        store     = VectorStore(vector_store_dir, dimension=generator.dimension)
    except Exception as exc:
        logger.error("Failed to initialise shared pipeline resources: %s", exc, exc_info=True)
        return [
            {
                "document_id": None,
                "filename":    f.filename or "unknown",
                "status":      "failed",
                "chunk_count": 0,
                "vector_count": 0,
                "error":       f"Pipeline initialisation error: {exc}",
            }
            for f in files
        ]

    results = []
    any_completed = False
    for file in files:
        result = run_pipeline(file, config, generator=generator, store=store)
        if result.get("status") == "completed":
            any_completed = True
        results.append(result)

    # Persist the vector store once if any file added new vectors
    if any_completed:
        try:
            store.save()
        except Exception as exc:
            logger.error("Final vector store save failed: %s", exc, exc_info=True)

    return results
