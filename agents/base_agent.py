"""
agents/base_agent.py
---------------------
Shared base class and text-parsing utilities for all Milestone 2 agents.

Provides:
  - Lazy initialisation of EmbeddingGenerator and VectorStore
  - RAG similarity retrieval (`retrieve`, `retrieve_multi`)
  - Shared section-aware, CSV-aware, and sentence-level unit extraction
  - Semantic similarity scoring using the loaded embedding model
  - Safe empty-store handling
"""

import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)

NOT_SPECIFIED = "Not specified in uploaded documents."
_GENERATOR_CACHE: Dict[str, Any] = {}


class BaseAgent:
    """
    Abstract base for project intelligence agents.

    Each agent receives paths to the vector store and embedding model,
    loads them lazily on first query, and exposes a `run()` method.
    """

    def __init__(
        self,
        vector_store_dir: Path,
        embedding_model: str = "all-MiniLM-L6-v2",
        generator: Any = None,
    ):
        self._vector_store_dir = Path(vector_store_dir)
        self._embedding_model = embedding_model
        self._store = None
        self._generator = generator

    # ------------------------------------------------------------------
    # Lazy initialisation helpers
    # ------------------------------------------------------------------

    def _ensure_loaded(self) -> None:
        """Load vector store and embedding generator on first use."""
        from rag.embeddings import EmbeddingGenerator
        from rag.vector_store import VectorStore

        if self._generator is None:
            if self._embedding_model not in _GENERATOR_CACHE:
                _GENERATOR_CACHE[self._embedding_model] = EmbeddingGenerator(
                    model_name=self._embedding_model
                )
            self._generator = _GENERATOR_CACHE[self._embedding_model]

        # Always reload VectorStore so newly uploaded documents are visible
        # without needing to restart the Flask server.
        self._store = VectorStore(
            self._vector_store_dir,
            dimension=self._generator.dimension,
        )
        logger.debug(
            "%s: vector store ready (%d vectors)",
            self.__class__.__name__,
            self._store.vector_count,
        )

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------

    def retrieve(self, query_text: str, top_k: int = 15) -> List[Dict[str, Any]]:
        """
        Encode query_text and retrieve the top_k nearest chunks from FAISS.

        Returns list of metadata dicts with keys:
          document_id, source_file, chunk_index, chunk_text, distance
        Returns [] if the vector store is empty.
        """
        self._ensure_loaded()
        if self._store.vector_count == 0:
            logger.warning(
                "%s: vector store is empty — no chunks to retrieve",
                self.__class__.__name__,
            )
            return []

        embeddings = self._generator.generate([{
            "document_id": "query",
            "source_file": "query",
            "chunk_index": 0,
            "text": query_text,
        }])
        if not embeddings:
            return []

        query_vector = embeddings[0]["vector"]
        return self._store.query(query_vector, top_k=top_k)

    def retrieve_multi(
        self, queries: List[str], top_k_each: int = 12
    ) -> List[Dict[str, Any]]:
        """
        Run multiple semantic queries, deduplicate results by chunk identity,
        and preserve source metadata.
        """
        seen = set()
        results = []
        for q in queries:
            for chunk in self.retrieve(q, top_k=top_k_each):
                key = (chunk.get("document_id", ""), chunk.get("chunk_index", 0))
                if key not in seen:
                    seen.add(key)
                    results.append(chunk)
        return results

    def semantic_similarities(
        self, texts: List[str], reference_query: str
    ) -> List[float]:
        """
        Compute cosine similarities between each text in `texts` and
        `reference_query` using the already-loaded SentenceTransformer model.
        """
        if not texts:
            return []
        self._ensure_loaded()
        all_inputs = [reference_query] + texts
        chunks = [
            {
                "document_id": "sim",
                "source_file": "sim",
                "chunk_index": i,
                "text": t,
            }
            for i, t in enumerate(all_inputs)
        ]
        embs = self._generator.generate(chunks)
        vecs = np.array([e["vector"] for e in embs], dtype=np.float32)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        vecs = vecs / norms
        ref_vec = vecs[0]
        sims = vecs[1:] @ ref_vec
        return [float(s) for s in sims]

    # ------------------------------------------------------------------
    # Shared structured parsing helpers
    # ------------------------------------------------------------------

    @staticmethod
    def parse_kv_row(line: str) -> Optional[Dict[str, str]]:
        """
        Parse pipe-delimited CSV text lines (`col1=val1 | col2=val2 | ...`).
        Returns a lowercase-keyed dict if at least 2 key=value pairs exist,
        else None.
        """
        if "|" not in line or "=" not in line:
            return None
        parts = [p.strip() for p in line.split("|")]
        kv: Dict[str, str] = {}
        for part in parts:
            if "=" in part:
                k, v = part.split("=", 1)
                key = k.strip().lower().replace(" ", "_")
                val = v.strip()
                if key:
                    kv[key] = val
        return kv if len(kv) >= 2 else None

    @staticmethod
    def extract_candidate_units(chunk: Dict[str, Any]) -> List[Dict[str, str]]:
        """
        Split a retrieved chunk into structured candidate units, each carrying:
          - text: clean statement / bullet / CSV row
          - section: nearest preceding heading/section label (if detected)
          - kind: "csv" | "bullet" | "sentence"
          - source_document: original filename
          - chunk_text: verbatim chunk snippet for evidence
        """
        raw = chunk.get("chunk_text", "")
        source_file = chunk.get("source_file", "unknown")
        units: List[Dict[str, str]] = []
        current_section = ""

        # Heading pattern: markdown `# Title`, numbered `1. Title`, or `Title:`
        heading_re = re.compile(
            r"^(?:#{1,4}\s+|(?:\d+\.)+\s+)?([A-Za-z][A-Za-z0-9 &/\-]{2,60}):?\s*$"
        )
        bullet_re = re.compile(r"^(?:[-*•·]|\d+[.)])\s+(.+)$")

        prose_buffer: List[str] = []

        def flush_prose() -> None:
            if not prose_buffer:
                return
            joined = " ".join(prose_buffer).strip()
            prose_buffer.clear()
            sentences = re.split(r"(?<=[.!?])\s+", joined)
            for sent in sentences:
                s = sent.strip()
                if len(s.split()) >= 4 and len(s) >= 15:
                    units.append({
                        "text": s,
                        "section": current_section,
                        "kind": "sentence",
                        "source_document": source_file,
                        "chunk_text": raw,
                    })

        for line in raw.splitlines():
            stripped = line.strip()
            if not stripped:
                flush_prose()
                continue

            # Check CSV row first
            if "|" in stripped and "=" in stripped and BaseAgent.parse_kv_row(stripped):
                flush_prose()
                units.append({
                    "text": stripped,
                    "section": current_section,
                    "kind": "csv",
                    "source_document": source_file,
                    "chunk_text": raw,
                })
                continue

            # Check bullet / numbered list item
            b_match = bullet_re.match(stripped)
            if b_match:
                flush_prose()
                item_text = b_match.group(1).strip()
                if len(item_text) >= 8:
                    units.append({
                        "text": item_text,
                        "section": current_section,
                        "kind": "bullet",
                        "source_document": source_file,
                        "chunk_text": raw,
                    })
                continue

            # Check section heading (short line ending with ':' or markdown '#')
            is_md_heading = stripped.startswith("#")
            ends_colon = stripped.endswith(":") and len(stripped.split()) <= 8
            h_match = heading_re.match(stripped)
            if (is_md_heading or ends_colon) and h_match:
                flush_prose()
                current_section = h_match.group(1).strip().lower()
                continue

            # Check inline "Label: value" on a single line (e.g. "Objective: ...")
            if ":" in stripped and len(stripped.split(":", 1)[0].split()) <= 4:
                label, rest = stripped.split(":", 1)
                if rest.strip() and len(rest.strip()) >= 6:
                    flush_prose()
                    units.append({
                        "text": stripped,
                        "section": label.strip().lower(),
                        "kind": "bullet",
                        "source_document": source_file,
                        "chunk_text": raw,
                    })
                    continue

            prose_buffer.append(stripped)

        flush_prose()
        return units

    @staticmethod
    def _normalise_key(text: str) -> str:
        """Normalize text for near-duplicate suppression."""
        cleaned = re.sub(r"\s+", " ", text.lower()).strip()
        return cleaned[:85]

    @staticmethod
    def _empty_store_response(agent_name: str) -> Dict[str, Any]:
        return {
            "status": "no_data",
            "message": f"{agent_name}: No documents have been indexed yet. Upload documents first.",
            "agent": agent_name,
        }
