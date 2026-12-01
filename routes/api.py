"""
routes/api.py
--------------
API Blueprint — JSON endpoints consumed by the dashboard JavaScript.

Endpoints:
  POST /api/upload    — accept files, run full ingestion + RAG pipeline
  GET  /api/status    — return dashboard overview metrics from vector store
  POST /api/analyze   — run ScopeAgent, RiskAgent, and BlockerAgent
  GET  /api/analysis  — return the latest persisted multi-agent analysis

Requirements: Milestone 1 (7.2–7.4, 8.5–8.6) & Milestone 2 (Multi-Agent UI)
"""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request

from agents.blocker_agent import BlockerAgent
from agents.risk_agent import RiskAgent
from agents.scope_agent import ScopeAgent
from pipeline.ingest_pipeline import run_pipeline_batch
from rag.vector_store import METADATA_FILE

logger = logging.getLogger(__name__)

api_bp = Blueprint("api", __name__)

ANALYSIS_CACHE_FILE = "latest_analysis.json"


def _analysis_cache_path() -> Path:
    return Path(current_app.config["VECTOR_STORE_DIR"]) / ANALYSIS_CACHE_FILE


@api_bp.route("/upload", methods=["POST"])
def upload():
    """
    Accept one or more files, run the full ingestion pipeline on each,
    and return per-file results.
    """
    files = request.files.getlist("files")
    if not files or all(f.filename == "" for f in files):
        logger.warning("Upload request received with no files.")
        return jsonify({"error": "No files provided in the request."}), 400

    logger.info("Upload request: %d file(s)", len(files))
    results = run_pipeline_batch(files, current_app.config)
    return jsonify({"results": results}), 200


@api_bp.route("/status", methods=["GET"])
def status():
    """
    Return dashboard overview metrics sourced from the persisted vector store.
    """
    vector_store_dir = Path(current_app.config["VECTOR_STORE_DIR"])
    meta_path = vector_store_dir / METADATA_FILE

    supported_formats = sorted(
        current_app.config.get("ALLOWED_EXTENSIONS", {"pdf", "docx", "csv", "txt"})
    )

    if not meta_path.exists():
        return jsonify({
            "total_documents": 0,
            "supported_formats": supported_formats,
            "documents": [],
            "total_chunks": 0,
            "total_vectors": 0,
            "vector_store_initialized": False,
        }), 200

    try:
        with open(meta_path, "r", encoding="utf-8") as f:
            metadata = json.load(f)
    except Exception as exc:
        logger.error("Failed to read vector store metadata: %s", exc, exc_info=True)
        return jsonify({
            "total_documents": 0,
            "supported_formats": supported_formats,
            "documents": [],
            "total_chunks": 0,
            "total_vectors": 0,
            "vector_store_initialized": False,
            "error": str(exc),
        }), 200

    doc_map: dict = {}
    for entry in metadata:
        doc_id = entry.get("document_id", "unknown")
        if doc_id not in doc_map:
            doc_map[doc_id] = {
                "document_id": doc_id,
                "filename": entry.get("source_file", "unknown"),
                "file_type": Path(entry.get("source_file", "")).suffix.lstrip(".").lower(),
                "status": "completed",
                "chunk_count": 0,
            }
        doc_map[doc_id]["chunk_count"] += 1

    documents = list(doc_map.values())
    total_chunks = sum(d["chunk_count"] for d in documents)
    total_vectors = len(metadata)

    return jsonify({
        "total_documents": len(documents),
        "supported_formats": supported_formats,
        "documents": documents,
        "total_chunks": total_chunks,
        "total_vectors": total_vectors,
        "vector_store_initialized": True,
    }), 200


@api_bp.route("/analyze", methods=["POST"])
def analyze():
    """
    Run all three independent Milestone 2 agents against the FAISS vector store
    and return their combined structured outputs.
    """
    vector_store_dir = Path(current_app.config["VECTOR_STORE_DIR"])
    embedding_model = current_app.config.get("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

    logger.info("Starting multi-agent project analysis...")

    scope_agent = ScopeAgent(vector_store_dir, embedding_model=embedding_model)
    risk_agent = RiskAgent(vector_store_dir, embedding_model=embedding_model)
    blocker_agent = BlockerAgent(vector_store_dir, embedding_model=embedding_model)

    scope_result = scope_agent.run(current_app.config)
    risk_result = risk_agent.run(current_app.config)
    blocker_result = blocker_agent.run(current_app.config)

    if (
        scope_result.get("status") == "no_data"
        and risk_result.get("status") == "no_data"
        and blocker_result.get("status") == "no_data"
    ):
        return jsonify({
            "status": "no_data",
            "message": "No documents have been uploaded and indexed yet. Upload project documents first.",
            "scope": scope_result,
            "risks": risk_result,
            "blockers": blocker_result,
        }), 400

    payload = {
        "status": "ok",
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "scope": scope_result,
        "risks": risk_result,
        "blockers": blocker_result,
    }

    try:
        cache_path = _analysis_cache_path()
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
    except Exception as exc:
        logger.warning("Could not persist latest analysis cache: %s", exc)

    logger.info("Multi-agent project analysis completed.")
    return jsonify(payload), 200


@api_bp.route("/analysis", methods=["GET"])
def get_analysis():
    """Return the latest persisted multi-agent analysis if available."""
    cache_path = _analysis_cache_path()
    if not cache_path.exists():
        return jsonify({"status": "no_analysis"}), 200

    try:
        with open(cache_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return jsonify(data), 200
    except Exception as exc:
        logger.error("Failed to load cached analysis: %s", exc)
        return jsonify({"status": "error", "message": str(exc)}), 500
