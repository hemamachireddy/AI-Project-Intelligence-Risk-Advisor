"""
tests/test_rag_pipeline.py
---------------------------
Unit and integration tests for the RAG pipeline.

Covers:
  - Chunking (non-empty text, overlap, metadata, empty input, no empty chunks)
  - Embedding generation (count invariant, dimension consistency, empty input)
  - Vector store (add, count, round-trip persistence, empty add)
  - Full pipeline integration (run_pipeline with TXT fixture)
"""
import pytest
from pathlib import Path
from models import DocumentRecord, Chunk


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_record(text: str, doc_id: str = "test001", filename: str = "test.txt") -> DocumentRecord:
    return {
        "document_id":        doc_id,
        "original_filename":  filename,
        "sanitised_filename": filename,
        "file_type":          "txt",
        "extracted_text":     text,
        "upload_timestamp":   "2025-01-01T00:00:00+00:00",
        "processing_status":  "completed",
        "error_message":      None,
    }


def make_chunks(texts, doc_id="test001"):
    return [
        {"document_id": doc_id, "source_file": "test.txt", "chunk_index": i, "text": t}
        for i, t in enumerate(texts)
    ]


# ---------------------------------------------------------------------------
# Chunking tests
# ---------------------------------------------------------------------------

class TestChunking:

    def test_chunk_non_empty_text(self):
        from rag.chunking import chunk_document
        record = make_record("This is a test. " * 50)
        chunks = chunk_document(record)
        assert len(chunks) > 0

    def test_chunk_returns_list_of_dicts(self):
        from rag.chunking import chunk_document
        record = make_record("Sample project text. " * 30)
        chunks = chunk_document(record)
        assert isinstance(chunks, list)
        for c in chunks:
            assert isinstance(c, dict)

    def test_chunk_metadata(self):
        from rag.chunking import chunk_document
        record = make_record("Text content. " * 40)
        chunks = chunk_document(record, chunk_size=100, chunk_overlap=10)
        for i, chunk in enumerate(chunks):
            assert "document_id" in chunk
            assert "source_file" in chunk
            assert "chunk_index" in chunk
            assert "text" in chunk
            assert chunk["document_id"] == "test001"
            assert chunk["source_file"] == "test.txt"
            # chunk_index values should be 0-based and sequential
            assert chunk["chunk_index"] == i

    def test_chunk_empty_text(self):
        from rag.chunking import chunk_document
        record = make_record("")
        chunks = chunk_document(record)
        assert chunks == []

    def test_chunk_whitespace_only_text(self):
        from rag.chunking import chunk_document
        record = make_record("   \n\t  \n  ")
        chunks = chunk_document(record)
        assert chunks == []

    def test_no_empty_chunks(self):
        from rag.chunking import chunk_document
        # Long text with varied content
        record = make_record(("The quick brown fox. " * 10 + "Project update: on schedule. " * 10) * 3)
        chunks = chunk_document(record, chunk_size=200, chunk_overlap=20)
        assert len(chunks) > 0
        for chunk in chunks:
            assert chunk["text"].strip() != "", f"Found empty chunk at index {chunk['chunk_index']}"

    def test_chunk_overlap(self):
        from rag.chunking import chunk_document
        # Use a text long enough for at least 2 chunks
        text = "ABCDEFGHIJ" * 20  # 200 chars
        record = make_record(text)
        chunks = chunk_document(record, chunk_size=50, chunk_overlap=10)
        assert len(chunks) >= 2
        # The end of chunk 0 and the start of chunk 1 should share 10 chars
        end_of_first  = chunks[0]["text"][-10:]
        start_of_second = chunks[1]["text"][:10]
        assert end_of_first == start_of_second, "Overlap not preserved between adjacent chunks"

    def test_chunk_size_respected(self):
        from rag.chunking import chunk_document
        record = make_record("x" * 1000)
        chunks = chunk_document(record, chunk_size=100, chunk_overlap=0)
        for chunk in chunks:
            assert len(chunk["text"]) <= 100


# ---------------------------------------------------------------------------
# Embedding tests (uses module-scoped fixture to avoid re-loading model)
# ---------------------------------------------------------------------------

class TestEmbeddingGenerator:

    def test_generate_returns_list(self, embedding_generator):
        chunks = make_chunks(["Hello world", "Risk analysis complete"])
        embeddings = embedding_generator.generate(chunks)
        assert isinstance(embeddings, list)

    def test_embedding_count_equals_chunk_count(self, embedding_generator):
        chunks = make_chunks(["One", "Two", "Three", "Four", "Five"])
        embeddings = embedding_generator.generate(chunks)
        assert len(embeddings) == len(chunks)

    def test_embedding_dimension_consistent(self, embedding_generator):
        chunks = make_chunks(["Short text", "A longer piece of text about project risks and mitigation strategies."])
        embeddings = embedding_generator.generate(chunks)
        assert len(embeddings) == 2
        dim_0 = len(embeddings[0]["vector"])
        dim_1 = len(embeddings[1]["vector"])
        assert dim_0 == dim_1
        assert dim_0 == embedding_generator.dimension

    def test_embedding_empty_input(self, embedding_generator):
        result = embedding_generator.generate([])
        assert result == []

    def test_embedding_preserves_order(self, embedding_generator):
        texts = [f"Document chunk number {i}" for i in range(5)]
        chunks = make_chunks(texts)
        embeddings = embedding_generator.generate(chunks)
        for i, (emb, chunk) in enumerate(zip(embeddings, chunks)):
            assert emb["chunk_text"] == chunk["text"], f"Order mismatch at index {i}"
            assert emb["chunk_index"] == chunk["chunk_index"]

    def test_embedding_fields(self, embedding_generator):
        chunks = make_chunks(["Test text"])
        embeddings = embedding_generator.generate(chunks)
        emb = embeddings[0]
        assert "document_id" in emb
        assert "source_file" in emb
        assert "chunk_index" in emb
        assert "chunk_text" in emb
        assert "vector" in emb
        assert isinstance(emb["vector"], list)
        assert len(emb["vector"]) > 0


# ---------------------------------------------------------------------------
# Vector store tests
# ---------------------------------------------------------------------------

class TestVectorStore:

    def _make_embeddings(self, generator, texts):
        chunks = make_chunks(texts)
        return generator.generate(chunks)

    def test_add_and_count(self, embedding_generator, vector_store_dir):
        from rag.vector_store import VectorStore
        store = VectorStore(vector_store_dir, dimension=embedding_generator.dimension)
        embeddings = self._make_embeddings(embedding_generator, ["One", "Two", "Three", "Four", "Five"])
        store.add(embeddings)
        assert store.vector_count == 5

    def test_empty_add_no_op(self, embedding_generator, vector_store_dir):
        from rag.vector_store import VectorStore
        store = VectorStore(vector_store_dir, dimension=embedding_generator.dimension)
        store.add([])
        assert store.vector_count == 0

    def test_round_trip_persistence(self, embedding_generator, tmp_path):
        from rag.vector_store import VectorStore
        store_dir = tmp_path / "vs_roundtrip"
        store_dir.mkdir()

        store = VectorStore(store_dir, dimension=embedding_generator.dimension)
        embeddings = self._make_embeddings(
            embedding_generator, ["Alpha", "Beta", "Gamma"]
        )
        store.add(embeddings)
        count_before = store.vector_count
        store.save()

        # Load fresh instance from same directory
        store2 = VectorStore(store_dir, dimension=embedding_generator.dimension)
        assert store2.vector_count == count_before, (
            f"Round-trip failed: had {count_before} before save, "
            f"got {store2.vector_count} after reload"
        )

    def test_vector_count_property(self, embedding_generator, vector_store_dir):
        from rag.vector_store import VectorStore
        store = VectorStore(vector_store_dir, dimension=embedding_generator.dimension)
        assert store.vector_count == 0
        embeddings = self._make_embeddings(embedding_generator, ["A", "B"])
        store.add(embeddings)
        assert store.vector_count == 2


# ---------------------------------------------------------------------------
# Full pipeline integration test
# ---------------------------------------------------------------------------

class TestFullPipeline:

    def test_full_pipeline_no_exception(self, upload_folder, vector_store_dir, sample_txt_path):
        """
        Run the complete pipeline (ingest -> chunk -> embed -> index)
        with a real TXT file and assert all stages succeed.
        """
        from pipeline.ingest_pipeline import run_pipeline
        from unittest.mock import MagicMock

        content = sample_txt_path.read_bytes()
        mock_file = MagicMock()
        mock_file.filename = "integration_test.txt"
        mock_file.read.return_value = content
        mock_file.seek.return_value = None

        config = {
            "UPLOAD_FOLDER":    upload_folder,
            "VECTOR_STORE_DIR": vector_store_dir,
            "CHUNK_SIZE":       500,
            "CHUNK_OVERLAP":    50,
            "EMBEDDING_MODEL":  "all-MiniLM-L6-v2",
        }

        result = run_pipeline(mock_file, config)

        assert result["status"] == "completed", f"Pipeline failed: {result.get('error')}"
        assert result["chunk_count"] > 0, "Expected at least one chunk"
        assert result["vector_count"] > 0, "Expected at least one vector"
        assert result["document_id"] is not None
        assert result["filename"] == "integration_test.txt"

    def test_pipeline_rejects_invalid_extension(self, upload_folder, vector_store_dir):
        from pipeline.ingest_pipeline import run_pipeline
        from unittest.mock import MagicMock

        mock_file = MagicMock()
        mock_file.filename = "malware.exe"
        mock_file.read.return_value = b"bad content"
        mock_file.seek.return_value = None

        config = {
            "UPLOAD_FOLDER":    upload_folder,
            "VECTOR_STORE_DIR": vector_store_dir,
            "CHUNK_SIZE":       500,
            "CHUNK_OVERLAP":    50,
            "EMBEDDING_MODEL":  "all-MiniLM-L6-v2",
        }

        result = run_pipeline(mock_file, config)
        assert result["status"] == "failed"
        assert "error" in result

    def test_pipeline_batch_independent_failures(self, upload_folder, vector_store_dir, sample_txt_path):
        """A failed file in a batch must not block other files."""
        from pipeline.ingest_pipeline import run_pipeline_batch
        from unittest.mock import MagicMock

        content = sample_txt_path.read_bytes()

        good_file = MagicMock()
        good_file.filename = "good.txt"
        good_file.read.return_value = content
        good_file.seek.return_value = None

        bad_file = MagicMock()
        bad_file.filename = "bad.exe"
        bad_file.read.return_value = b"bad content"
        bad_file.seek.return_value = None

        config = {
            "UPLOAD_FOLDER":    upload_folder,
            "VECTOR_STORE_DIR": vector_store_dir,
            "CHUNK_SIZE":       500,
            "CHUNK_OVERLAP":    50,
            "EMBEDDING_MODEL":  "all-MiniLM-L6-v2",
        }

        results = run_pipeline_batch([good_file, bad_file], config)
        assert len(results) == 2

        statuses = {r["filename"]: r["status"] for r in results}
        assert statuses["good.txt"] == "completed"
        assert statuses["bad.exe"] == "failed"
