"""
agents/scope_agent.py
----------------------
Agent 1: Scope and Deliverable Extraction Agent.

Extracts project name, objectives, goals, scope, deliverables, milestones,
timelines, responsibilities, and important requirements from RAG-retrieved
document chunks.

Design principles:
  - Strictly grounded in uploaded documents retrieved via FAISS.
  - Preserves source document reference and verbatim evidence for every item.
  - Distinguishes explicit statements from inferred items.
  - Returns "Not specified in uploaded documents." / empty lists when absent.
"""

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List

from agents.base_agent import BaseAgent, NOT_SPECIFIED

logger = logging.getLogger(__name__)

SCOPE_QUERIES = [
    "project name title overview summary charter",
    "project objectives purpose mission problem statement",
    "project goals target outcomes success criteria",
    "project scope in scope out of scope boundaries exclusions",
    "expected deliverables outputs artifacts reports system modules",
    "project milestones phases sprint release gate",
    "project timeline schedule start date end date target date duration",
    "assigned responsibilities roles owner team lead manager developer",
    "important project requirements functional non-functional specifications",
]

# Section header hints -> target category (marks extraction as "explicit")
SECTION_CATEGORY_MAP = {
    "objective": "objectives",
    "objectives": "objectives",
    "project objectives": "objectives",
    "purpose": "objectives",
    "goal": "goals",
    "goals": "goals",
    "project goals": "goals",
    "success criteria": "goals",
    "scope": "scope",
    "project scope": "scope",
    "in scope": "scope",
    "out of scope": "scope",
    "scope boundaries": "scope",
    "deliverable": "deliverables",
    "deliverables": "deliverables",
    "expected deliverables": "deliverables",
    "outputs": "deliverables",
    "milestone": "milestones",
    "milestones": "milestones",
    "project milestones": "milestones",
    "phases": "milestones",
    "timeline": "timelines",
    "timelines": "timelines",
    "schedule": "timelines",
    "project timeline": "timelines",
    "responsibilities": "responsibilities",
    "roles": "responsibilities",
    "roles and responsibilities": "responsibilities",
    "team": "responsibilities",
    "owners": "responsibilities",
    "requirements": "requirements",
    "project requirements": "requirements",
    "functional requirements": "requirements",
    "non-functional requirements": "requirements",
}

CATEGORY_KEYWORDS = {
    "objectives": [
        "objective", "purpose", "aim to", "designed to", "enable", "problem statement",
        "mission", "intend",
    ],
    "goals": [
        "goal", "target", "kpi", "success criteria", "achieve", "improve", "reduce",
        "increase", "outcome",
    ],
    "scope": [
        "scope", "in-scope", "in scope", "out-of-scope", "out of scope", "excluded",
        "included", "boundary", "covers", "limitation", "phase 1", "phase 2",
    ],
    "deliverables": [
        "deliverable", "deliver ", "produce", "artifact", "documentation", "dashboard",
        "report", "prototype", "api", "module", "pipeline", "specification", "release",
    ],
    "milestones": [
        "milestone", "m1", "m2", "m3", "phase ", "kickoff", "sign-off", "signoff",
        "uat", "go-live", "beta", "alpha", "checkpoint", "gate",
    ],
    "timelines": [
        "timeline", "schedule", "week ", "month", "quarter", "q1", "q2", "q3", "q4",
        "deadline", "due date", "start date", "end date", "target date", "duration",
        "by ", "from ", "2024", "2025", "2026", "2027",
    ],
    "responsibilities": [
        "responsible", "responsibility", "owner", "assigned to", "managed by",
        "led by", "lead", "architect", "manager", "developer", "engineer", "analyst",
        "qa", "team",
    ],
    "requirements": [
        "requirement", "must ", "shall ", "should ", "needs to", "support ",
        "validation", "security", "performance", "compliance",
    ],
}

PROJECT_NAME_PATTERNS = [
    re.compile(r"(?:project\s+(?:name|title))\s*[:\-]\s*(.+)", re.IGNORECASE),
    re.compile(r"(?:^|\n)#\s+([^\n]{4,90})"),
    re.compile(r"(?:title)\s*[:\-]\s*(.+)", re.IGNORECASE),
    re.compile(r"\b(Project\s+[A-Z][A-Za-z0-9\-& ]{2,50})"),
]


def _extract_project_name(chunks: List[Dict[str, Any]]) -> str:
    """Extract the project name from retrieved chunks, or NOT_SPECIFIED."""
    for chunk in chunks:
        text = chunk.get("chunk_text", "")
        for pattern in PROJECT_NAME_PATTERNS:
            match = pattern.search(text)
            if match:
                candidate = match.group(1).strip().rstrip(".,;:")
                # Filter out generic headings like "Project Overview" or "Project Scope"
                lowered = candidate.lower()
                generic = {
                    "project overview", "project scope", "project proposal",
                    "project requirements", "project deliverables", "project risks",
                    "project milestones", "project timeline", "project summary",
                    "project goals", "project objectives", "project plan",
                }
                if lowered not in generic and 3 <= len(candidate) <= 90:
                    return candidate
    return NOT_SPECIFIED


def _best_categories(unit: Dict[str, str]) -> List[tuple]:
    """
    Determine matching categories for a single extracted unit.
    Returns list of (category_name, information_type) tuples.
    """
    text = unit["text"]
    lower = text.lower()
    section = unit.get("section", "").lower().strip()
    matches: List[tuple] = []

    # 1. Explicit section header match
    for sec_key, cat in SECTION_CATEGORY_MAP.items():
        if sec_key == section or sec_key in section:
            matches.append((cat, "explicit"))
            break

    # 2. CSV row structured column mapping
    if unit["kind"] == "csv":
        kv = BaseAgent.parse_kv_row(text)
        if kv:
            if any(k in kv for k in ("milestone", "phase")):
                matches.append(("milestones", "explicit"))
            if any(k in kv for k in ("deliverable", "output", "artifact")):
                matches.append(("deliverables", "explicit"))
            if any(k in kv for k in ("owner", "assigned_to", "assignee", "responsible", "lead")):
                matches.append(("responsibilities", "explicit"))
            if any(k in kv for k in ("due_date", "deadline", "target_date", "start_date", "end_date", "timeline")):
                matches.append(("timelines", "explicit"))
            if "task_name" in kv or "task" in kv:
                if not matches:
                    matches.append(("deliverables", "inferred"))
            return matches

    # 3. Keyword scoring for explicit vs inferred placement
    scores: Dict[str, int] = {}
    for cat, keywords in CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in lower)
        if score > 0:
            scores[cat] = score

    if not matches and scores:
        top_cat = max(scores, key=lambda k: scores[k])
        # Direct marker phrases -> explicit; indirect phrasing -> inferred
        explicit_markers = (
            "objective", "goal", "scope", "deliverable", "milestone",
            "timeline", "schedule", "responsible", "owner", "assigned to",
            "requirement", "must ", "shall ",
        )
        info_type = "explicit" if any(m in lower for m in explicit_markers) else "inferred"
        matches.append((top_cat, info_type))

        # Allow secondary timeline/responsibility capture if strongly present in same sentence
        for sec_cat in ("timelines", "responsibilities"):
            if sec_cat != top_cat and scores.get(sec_cat, 0) >= 2:
                matches.append((sec_cat, "explicit"))

    return matches


def _dedup_items(items: List[Dict[str, str]], max_items: int = 12) -> List[Dict[str, str]]:
    seen = set()
    unique: List[Dict[str, str]] = []
    for item in items:
        key = BaseAgent._normalise_key(item["text"])
        if key and key not in seen:
            seen.add(key)
            unique.append(item)
        if len(unique) >= max_items:
            break
    return unique


class ScopeAgent(BaseAgent):
    """
    Agent 1: Extracts project scope, objectives, goals, deliverables,
    milestones, timelines, responsibilities, and requirements from
    RAG-retrieved project documents.
    """

    def run(self, config: Dict[str, Any] = None) -> Dict[str, Any]:
        """Run scope and deliverable extraction across indexed documents."""
        try:
            self._ensure_loaded()

            if self._store.vector_count == 0:
                resp = self._empty_store_response("ScopeAgent")
                resp.update({
                    "project_name": NOT_SPECIFIED,
                    "objectives": [],
                    "goals": [],
                    "scope": [],
                    "deliverables": [],
                    "milestones": [],
                    "timelines": [],
                    "responsibilities": [],
                    "requirements": [],
                    "source_documents": [],
                })
                return resp

            chunks = self.retrieve_multi(SCOPE_QUERIES, top_k_each=12)
            if not chunks:
                resp = self._empty_store_response("ScopeAgent")
                resp.update({
                    "status": "ok",
                    "message": "No scope-related content found in uploaded documents.",
                    "project_name": NOT_SPECIFIED,
                    "objectives": [],
                    "goals": [],
                    "scope": [],
                    "deliverables": [],
                    "milestones": [],
                    "timelines": [],
                    "responsibilities": [],
                    "requirements": [],
                    "source_documents": [],
                })
                return resp

            project_name = _extract_project_name(chunks)
            buckets: Dict[str, List[Dict[str, str]]] = {
                "objectives": [],
                "goals": [],
                "scope": [],
                "deliverables": [],
                "milestones": [],
                "timelines": [],
                "responsibilities": [],
                "requirements": [],
            }
            source_docs = set()

            for chunk in chunks:
                source_docs.add(chunk.get("source_file", "unknown"))
                units = self.extract_candidate_units(chunk)
                for unit in units:
                    cat_matches = _best_categories(unit)
                    for cat, info_type in cat_matches:
                        if cat in buckets:
                            buckets[cat].append({
                                "text": unit["text"],
                                "source_document": unit["source_document"],
                                "information_type": info_type,
                                "evidence": unit["chunk_text"][:280].strip(),
                            })

            deduped = {k: _dedup_items(v, max_items=12) for k, v in buckets.items()}

            result = {
                "status": "ok",
                "project_name": project_name,
                "objectives": deduped["objectives"],
                "goals": deduped["goals"],
                "scope": deduped["scope"],
                "deliverables": deduped["deliverables"],
                "milestones": deduped["milestones"],
                "timelines": deduped["timelines"],
                "responsibilities": deduped["responsibilities"],
                "requirements": deduped["requirements"],
                "source_documents": sorted(source_docs),
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
            logger.info(
                "ScopeAgent: project='%s', objectives=%d, deliverables=%d, milestones=%d",
                project_name,
                len(result["objectives"]),
                len(result["deliverables"]),
                len(result["milestones"]),
            )
            return result

        except Exception as exc:
            logger.error("ScopeAgent.run() failed: %s", exc, exc_info=True)
            return {
                "status": "error",
                "message": f"Scope extraction failed: {exc}",
                "agent": "ScopeAgent",
                "project_name": NOT_SPECIFIED,
                "objectives": [],
                "goals": [],
                "scope": [],
                "deliverables": [],
                "milestones": [],
                "timelines": [],
                "responsibilities": [],
                "requirements": [],
                "source_documents": [],
            }
