# rag/embeddings.py
import logging
from typing import List
from sentence_transformers import SentenceTransformer
from models import Chunk, Embedding

logger = logging.getLogger(__name__)


class EmbeddingGenerator:
    """
    Wraps a Sentence Transformers model for chunk embedding.
    Instantiate once and reuse — loading the model is expensive (~90 MB).

    Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        logger.info("Loading embedding model: %s", model_name)
        try:
            # Prefer locally cached model first so offline/sandbox runs do not hang on hub checks
            self._model = SentenceTransformer(model_name, local_files_only=True)
        except Exception:
            self._model = SentenceTransformer(model_name)

        if hasattr(self._model, "get_embedding_dimension"):
            self.dimension = self._model.get_embedding_dimension()
        else:
            self.dimension = self._model.get_sentence_embedding_dimension()

    def generate(self, chunks: List[Chunk]) -> List[Embedding]:
        """
        Converts a list of Chunks into Embeddings.

        - Returns [] on empty input (Requirement 5.4).
        - Preserves chunk order in the returned list (Requirement 5.3).
        - Stores chunk_text in each Embedding for future retrieval display.
        - Raises ValueError with descriptive message on model encoding
          failure (Requirement 5.5).
        """
        if not chunks:
            return []

        texts = [chunk["text"] for chunk in chunks]
        try:
            vectors = self._model.encode(texts, convert_to_numpy=True)
        except Exception as exc:
            msg = (
                f"Embedding generation failed for batch of {len(chunks)} chunks: {exc}"
            )
            logger.error(msg, exc_info=True)
            raise ValueError(msg) from exc

        embeddings: List[Embedding] = []
        for chunk, vector in zip(chunks, vectors):
            embeddings.append({
                "document_id": chunk["document_id"],
                "source_file": chunk["source_file"],
                "chunk_index": chunk["chunk_index"],
                "chunk_text": chunk["text"],
                "vector": vector.tolist(),
            })
        return embeddings
