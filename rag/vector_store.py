# rag/vector_store.py
import json
import logging
import numpy as np
import faiss
from pathlib import Path
from typing import List, Dict, Any

from models import Embedding

logger = logging.getLogger(__name__)

INDEX_FILE = "faiss.index"
METADATA_FILE = "metadata.json"


class VectorStore:
    """
    Wraps a FAISS flat (brute-force) L2 index for vector storage and retrieval.

    - On init: loads existing index+metadata from disk if both files exist,
      otherwise creates a fresh IndexFlatL2.
    - add(): inserts embeddings into FAISS and appends metadata.
    - save(): persists index and metadata atomically (temp file + rename).
    - vector_count property: returns self._index.ntotal.

    Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6
    """

    def __init__(self, store_dir: Path, dimension: int):
        self._store_dir = store_dir
        self._dimension = dimension
        self._metadata: List[Dict[str, Any]] = []

        index_path = store_dir / INDEX_FILE
        meta_path = store_dir / METADATA_FILE

        if index_path.exists() and meta_path.exists():
            logger.info("Loading existing FAISS index from %s", store_dir)
            self._index = faiss.read_index(str(index_path))
            with open(meta_path, "r", encoding="utf-8") as f:
                self._metadata = json.load(f)
        else:
            logger.info("Creating new FAISS flat L2 index (dim=%d)", dimension)
            self._index = faiss.IndexFlatL2(dimension)

    def add(self, embeddings: List[Embedding]) -> None:
        """
        Inserts embeddings into FAISS index and appends metadata.

        No-op on empty list (Requirement 6.5).
        Raises RuntimeError with descriptive message on FAISS failure
        (Requirement 6.6).
        """
        if not embeddings:
            return

        vectors = np.array(
            [emb["vector"] for emb in embeddings],
            dtype=np.float32,
        )
        try:
            self._index.add(vectors)
        except Exception as exc:
            msg = f"FAISS add failed: {exc}"
            logger.error(msg, exc_info=True)
            raise RuntimeError(msg) from exc

        for emb in embeddings:
            self._metadata.append({
                "document_id": emb["document_id"],
                "source_file": emb["source_file"],
                "chunk_index": emb["chunk_index"],
                "chunk_text": emb["chunk_text"],
            })

    def save(self) -> None:
        """
        Persists FAISS index and metadata JSON to disk atomically.

        Writes metadata to a .tmp file first, then renames to avoid
        corruption on failure.  Logs and re-raises on exception without
        corrupting existing files (Requirement 6.6).
        """
        self._store_dir.mkdir(parents=True, exist_ok=True)
        index_path = self._store_dir / INDEX_FILE
        meta_path = self._store_dir / METADATA_FILE
        tmp_meta = self._store_dir / "metadata.tmp.json"

        try:
            faiss.write_index(self._index, str(index_path))
            with open(tmp_meta, "w", encoding="utf-8") as f:
                json.dump(self._metadata, f, indent=2)
            tmp_meta.replace(meta_path)  # Atomic rename — avoids partial writes
        except Exception as exc:
            msg = f"VectorStore save failed: {exc}"
            logger.error(msg, exc_info=True)
            raise RuntimeError(msg) from exc

    def query(self, query_vector: List[float], top_k: int = 10) -> List[Dict[str, Any]]:
        """
        Retrieve the top_k most similar chunks from the FAISS index.

        Parameters
        ----------
        query_vector : List[float]
            The query embedding vector (same dimension as stored vectors).
        top_k : int
            Number of nearest neighbours to return.

        Returns
        -------
        List[Dict[str, Any]]
            List of metadata dicts, each containing:
            document_id, source_file, chunk_index, chunk_text.
            Returns [] if the index is empty or top_k=0.
        """
        if self._index.ntotal == 0 or top_k <= 0 or not query_vector:
            return []

        if len(query_vector) != self._dimension:
            logger.warning(
                "Query vector dimension mismatch: expected %d, got %d",
                self._dimension,
                len(query_vector),
            )
            return []

        k = min(top_k, self._index.ntotal)
        query_arr = np.array([query_vector], dtype=np.float32)
        distances, indices = self._index.search(query_arr, k)

        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx != -1 and idx < len(self._metadata):
                entry = dict(self._metadata[idx])
                entry["distance"] = round(float(dist), 4)
                results.append(entry)
        return results

    def get_all_metadata(self) -> List[Dict[str, Any]]:
        """Return a shallow copy of all stored chunk metadata entries."""
        return [dict(entry) for entry in self._metadata]

    def get_document_names(self) -> List[str]:
        """Return sorted unique source filenames currently in the index."""
        return sorted({
            entry.get("source_file", "unknown")
            for entry in self._metadata
            if entry.get("source_file")
        })

    @property
    def vector_count(self) -> int:
        """Returns the total number of vectors stored in the FAISS index."""
        return self._index.ntotal
