"""
agents/risk_agent.py
---------------------
Agent 2: Risk Detection and Delivery Forecasting Agent.

Analyses RAG-retrieved project document chunks to identify:
  - Schedule risks, missing/unrealistic deadlines, dependency gaps,
    resource risks, incomplete requirements, delayed deliverables,
    planning issues, and delivery challenges.
  - Clearly distinguishes document-supported risks from risks inferred
    from missing project information.
  - Produces an evidence-grounded delivery forecast without inventing
    exact dates or unstated dependencies.
"""

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List

from agents.base_agent import BaseAgent

logger = logging.getLogger(__name__)

RISK_QUERIES = [
    "risk issue concern problem threat vulnerability",
    "schedule delay slippage overdue late behind timeline",
    "missing deadline unrealistic timeline tight schedule",
    "dependency gap external vendor third party API waiting on",
    "resource shortage capacity bandwidth skill constraint",
    "incomplete requirement unclear specification ambiguous TBD",
    "delayed deliverable missed milestone at risk status",
    "project planning issue assumption limitation bottleneck",
]

CATEGORY_RULES = [
    ("Dependency Gap", [
        "dependency", "external vendor", "third-party", "third party", "waiting on",
        "api integration", "upstream", "downstream", "handoff", "prerequisite",
    ]),
    ("Delayed Deliverable", [
        "delayed", "delay", "overdue", "late", "behind schedule", "missed",
        "slipped", "slippage", "at risk", "postponed",
    ]),
    ("Schedule Risk", [
        "schedule", "timeline", "tight deadline", "unrealistic", "aggressive",
        "compression", "critical path", "buffer", "go-live",
    ]),
    ("Resource Risk", [
        "resource", "shortage", "bandwidth", "capacity", "understaffed",
        "single point of failure", "unavailable", "leave", "turnover", "budget",
    ]),
    ("Requirement Gap", [
        "incomplete", "unclear", "ambiguous", "tbd", "to be decided",
        "undefined", "missing requirement", "not finalized", "pending spec",
    ]),
    ("Planning Issue", [
        "assumption", "planning", "no mitigation", "unassigned", "untracked",
        "scope creep", "change request", "rework",
    ]),
]

SEVERITY_HIGH = [
    "critical", "showstopper", "urgent", "severe", "major", "high risk",
    "high", "significantly delayed", "must resolve", "immediately",
    "failed", "failure", "overrun", "escalate", "escalation", "cannot proceed",
    "blocked", "blocker", "no backup", "single point of failure",
]
SEVERITY_MEDIUM = [
    "risk", "concern", "issue", "problem", "delay", "slippage", "behind",
    "dependency", "waiting", "pending", "overdue", "uncertain", "unclear",
    "may affect", "could impact", "potential", "shortage", "constraint",
    "limitation", "gap", "tbd", "incomplete", "at risk",
]
SEVERITY_LOW = [
    "minor", "low impact", "low risk", "unlikely", "manageable", "monitor",
    "watch", "awareness",
]

MITIGATION_MAP = {
    "Dependency Gap": "Establish explicit SLA/handoff dates with the dependency owner and prepare a mock or fallback interface.",
    "Delayed Deliverable": "Re-baseline the affected deliverable, assign dedicated recovery capacity, and review critical-path impact.",
    "Schedule Risk": "Add schedule buffer, sequence high-risk tasks earlier, and hold twice-weekly milestone checkpoints.",
    "Resource Risk": "Cross-train backup team members, rebalance workload, or escalate staffing gaps to project leadership.",
    "Requirement Gap": "Schedule a focused requirements sign-off workshop to freeze ambiguous specifications before implementation.",
    "Planning Issue": "Document explicit ownership, acceptance criteria, and change-control thresholds in the project plan.",
    "Delivery Challenge": "Review the challenge in sprint risk triage and document an owner-backed contingency plan.",
}

IMPACT_MAP = {
    "Dependency Gap": "May stall downstream integration or testing if the external/upstream dependency slips.",
    "Delayed Deliverable": "Directly threatens upcoming milestone completion and downstream dependent tasks.",
    "Schedule Risk": "Increases probability of milestone slippage or compressed QA/UAT cycles.",
    "Resource Risk": "Reduces delivery velocity and creates bottleneck exposure on key tasks.",
    "Requirement Gap": "Increases likelihood of rework, scope creep, and late-stage defect discovery.",
    "Planning Issue": "Weakens schedule predictability and accountability across workstreams.",
    "Delivery Challenge": "May degrade delivery predictability or quality targets if left unaddressed.",
}

FORECAST_EVIDENCE_KW = [
    "deadline", "due date", "due_date", "target date", "completion", "go-live",
    "delivery", "schedule", "timeline", "milestone", "sprint", "quarter",
    "q1", "q2", "q3", "q4", "2024", "2025", "2026", "2027", "on track", "behind",
    "at risk", "delayed",
]


def _classify_category(text: str) -> str:
    lower = text.lower()
    for category, keywords in CATEGORY_RULES:
        if any(kw in lower for kw in keywords):
            return category
    return "Delivery Challenge"


def _classify_severity_and_likelihood(text: str, kv: Dict[str, str] = None) -> tuple:
    lower = text.lower()
    if kv:
        sev_val = kv.get("severity", "").lower()
        lik_val = kv.get("likelihood", "").lower()
        status_val = kv.get("status", "").lower()
        if sev_val in ("high", "critical"):
            return "High", ("High" if lik_val in ("high", "critical") else "Medium")
        if sev_val == "low":
            return "Low", ("Low" if lik_val == "low" else "Medium")
        if "blocked" in status_val or "at risk" in status_val or "delayed" in status_val:
            return "High", "High"

    if any(kw in lower for kw in SEVERITY_HIGH):
        likelihood = "High" if any(k in lower for k in ("blocked", "delayed", "overdue", "critical", "urgent")) else "Medium"
        return "High", likelihood
    if any(kw in lower for kw in SEVERITY_LOW):
        return "Low", "Low"
    return "Medium", "Medium"


def _build_risk_title(text: str, category: str) -> str:
    cleaned = re.sub(r"^(?:risk|issue|concern|note|warning)\s*[:\-]\s*", "", text.strip(), flags=re.IGNORECASE)
    words = cleaned.split()
    snippet = " ".join(words[:9])
    if len(words) > 9:
        snippet += "..."
    return f"{category}: {snippet}" if snippet else category


def _detect_missing_info_risks(chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Identify potential risks strictly inferred from missing project information
    (e.g., missing deadlines, missing owners, missing risk mitigation).
    Clearly labelled with risk_origin='inferred_from_gap'.
    """
    full_corpus = "\n".join(c.get("chunk_text", "") for c in chunks)
    lower_corpus = full_corpus.lower()
    inferred: List[Dict[str, Any]] = []

    has_dates = bool(re.search(
        r"\b(?:\d{4}-\d{2}-\d{2}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}|\bq[1-4]\s+20\d{2}|week\s+\d+)\b",
        lower_corpus,
    ))
    if not has_dates:
        inferred.append({
            "risk_title": "Inferred Gap: Missing Explicit Delivery Deadlines",
            "description": "Uploaded documents do not specify concrete target dates or deadlines for deliverables/milestones.",
            "category": "Schedule Risk",
            "severity": "Medium",
            "likelihood": "Medium",
            "impact": "Without explicit target dates, schedule slippage cannot be tracked or forecasted reliably.",
            "evidence": "Inferred from absence of concrete date/milestone timelines across retrieved chunks.",
            "source_document": "Cross-document analysis (missing information)",
            "mitigation": "Define and document baseline target dates for each milestone and deliverable.",
            "risk_origin": "inferred_from_gap",
        })

    has_owners = any(
        kw in lower_corpus
        for kw in ("owner", "assigned", "responsible", "lead", "manager", "developer", "engineer")
    )
    if not has_owners:
        inferred.append({
            "risk_title": "Inferred Gap: Unclear Task & Deliverable Ownership",
            "description": "No explicit task owners or responsible roles were detected in the retrieved project content.",
            "category": "Planning Issue",
            "severity": "Medium",
            "likelihood": "Medium",
            "impact": "Lack of named accountability increases risk of dropped handoffs and unresolved blockers.",
            "evidence": "Inferred from absence of role/owner assignments in retrieved chunks.",
            "source_document": "Cross-document analysis (missing information)",
            "mitigation": "Assign a single accountable owner to every milestone, risk, and deliverable.",
            "risk_origin": "inferred_from_gap",
        })

    return inferred


def _build_forecast(chunks: List[Dict[str, Any]], risks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Build an evidence-grounded delivery forecast.
    Never invents exact delivery dates.
    """
    has_timeline = any(
        any(kw in c.get("chunk_text", "").lower() for kw in FORECAST_EVIDENCE_KW)
        for c in chunks
    )

    doc_risks = [r for r in risks if r.get("risk_origin") == "document_supported"]
    high_count = sum(1 for r in doc_risks if r["severity"] == "High")
    med_count = sum(1 for r in doc_risks if r["severity"] == "Medium")
    low_count = sum(1 for r in doc_risks if r["severity"] == "Low")

    challenges = [
        f"[{r['severity']}] {r['risk_title']} ({r['source_document']})"
        for r in doc_risks[:6]
    ]

    if not has_timeline and not doc_risks:
        return {
            "status": "Insufficient Evidence",
            "challenges": ["No explicit schedule dates or risk indicators found in uploaded documents."],
            "explanation": (
                "Cannot forecast delivery status because uploaded documents do not provide "
                "sufficient timeline, milestone, or progress evidence. Exact delivery dates are not predicted."
            ),
            "available": False,
            "confidence": "Insufficient Data",
            "on_time_probability": None,
        }

    weight = min(high_count * 0.20 + med_count * 0.08 + low_count * 0.02, 0.90)
    on_time_prob = round(1.0 - weight, 2)

    if high_count >= 2 or weight >= 0.50:
        status = "At Risk"
        confidence = "Low"
    elif high_count >= 1 or med_count >= 2 or weight >= 0.25:
        status = "Needs Attention"
        confidence = "Medium"
    else:
        status = "On Track"
        confidence = "High" if has_timeline else "Medium"

    explanation = (
        f"Delivery outlook is '{status}' based on {len(doc_risks)} document-supported risk(s) "
        f"({high_count} High, {med_count} Medium, {low_count} Low). "
        + (
            "Timeline references exist in uploaded documents, though exact completion dates are only "
            "cited where explicitly documented."
            if has_timeline
            else "No explicit end dates were provided in the documents, so exact delivery dates cannot be predicted."
        )
    )

    return {
        "status": status,
        "challenges": challenges if challenges else ["No major delivery challenges detected in retrieved documents."],
        "explanation": explanation,
        "available": True,
        "confidence": confidence,
        "on_time_probability": on_time_prob,
    }


class RiskAgent(BaseAgent):
    """
    Agent 2: Identifies project risks, dependency gaps, and delivery forecasts
    from RAG-retrieved project documents.
    """

    def run(self, config: Dict[str, Any] = None) -> Dict[str, Any]:
        """Run risk detection and delivery forecasting."""
        try:
            self._ensure_loaded()

            if self._store.vector_count == 0:
                resp = self._empty_store_response("RiskAgent")
                resp.update({
                    "identified_risks": [],
                    "dependency_gaps": [],
                    "delivery_forecast": {
                        "status": "Insufficient Evidence",
                        "challenges": [],
                        "explanation": "No documents have been indexed yet.",
                        "available": False,
                        "confidence": "Insufficient Data",
                        "on_time_probability": None,
                    },
                    "recommendations": [],
                    "source_documents": [],
                })
                return resp

            chunks = self.retrieve_multi(RISK_QUERIES, top_k_each=12)
            if not chunks:
                return {
                    "status": "ok",
                    "identified_risks": [],
                    "dependency_gaps": [],
                    "delivery_forecast": _build_forecast([], []),
                    "recommendations": [],
                    "source_documents": [],
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "message": "No risk-related content found in uploaded documents.",
                }

            all_signal_kw = set(SEVERITY_HIGH + SEVERITY_MEDIUM + SEVERITY_LOW)
            for _, kws in CATEGORY_RULES:
                all_signal_kw.update(kws)

            source_docs = set()
            identified_risks: List[Dict[str, Any]] = []
            dependency_gaps: List[Dict[str, Any]] = []
            seen_keys = set()

            for chunk in chunks:
                src = chunk.get("source_file", "unknown")
                source_docs.add(src)
                units = self.extract_candidate_units(chunk)

                for unit in units:
                    text = unit["text"]
                    lower = text.lower()
                    section = unit.get("section", "").lower()
                    kv = self.parse_kv_row(text) if unit["kind"] == "csv" else None

                    # Determine if unit carries a risk or dependency signal
                    has_risk_signal = any(kw in lower for kw in all_signal_kw)
                    in_risk_section = any(
                        s in section for s in ("risk", "challenge", "dependency", "issue", "gap", "concern")
                    )
                    csv_at_risk = bool(kv and any(
                        word in (kv.get("status", "") + " " + kv.get("risk", "") + " " + kv.get("notes", "")).lower()
                        for word in ("blocked", "delay", "risk", "overdue", "pending", "waiting", "late", "tbd")
                    ))

                    # Skip confirmed "completed" rows unless notes explicitly mention a risk/delay
                    if kv and kv.get("status", "").lower() in ("completed", "done", "closed") and not csv_at_risk:
                        continue

                    if not (has_risk_signal or in_risk_section or csv_at_risk):
                        continue

                    key = self._normalise_key(text)
                    if not key or key in seen_keys:
                        continue
                    seen_keys.add(key)

                    category = _classify_category(text)
                    severity, likelihood = _classify_severity_and_likelihood(text, kv=kv)
                    mitigation = MITIGATION_MAP.get(category, MITIGATION_MAP["Delivery Challenge"])
                    impact = IMPACT_MAP.get(category, IMPACT_MAP["Delivery Challenge"])

                    risk_item = {
                        "risk_title": _build_risk_title(text, category),
                        "description": text,
                        "category": category,
                        "severity": severity,
                        "likelihood": likelihood,
                        "impact": impact,
                        "evidence": unit["chunk_text"][:280].strip(),
                        "source_document": src,
                        "mitigation": mitigation,
                        "risk_origin": "document_supported",
                    }
                    identified_risks.append(risk_item)

                    if category == "Dependency Gap":
                        dependency_gaps.append({
                            "gap": risk_item["risk_title"],
                            "description": text,
                            "severity": severity,
                            "evidence": risk_item["evidence"],
                            "source_document": src,
                            "mitigation": mitigation,
                        })

            # Append potential risks inferred strictly from missing project information
            inferred_risks = _detect_missing_info_risks(chunks)
            identified_risks.extend(inferred_risks)

            # Sort: document_supported first or severity High -> Medium -> Low
            sev_order = {"High": 0, "Medium": 1, "Low": 2}
            origin_order = {"document_supported": 0, "inferred_from_gap": 1}
            identified_risks.sort(
                key=lambda r: (origin_order.get(r["risk_origin"], 1), sev_order.get(r["severity"], 1))
            )
            identified_risks = identified_risks[:18]

            delivery_forecast = _build_forecast(chunks, identified_risks)

            # Build deduplicated actionable recommendations
            recs = []
            seen_recs = set()
            for r in identified_risks:
                mit = r["mitigation"]
                if mit not in seen_recs:
                    seen_recs.add(mit)
                    recs.append(mit)

            result = {
                "status": "ok",
                "identified_risks": identified_risks,
                "dependency_gaps": dependency_gaps,
                "delivery_forecast": delivery_forecast,
                "recommendations": recs[:8],
                "source_documents": sorted(source_docs),
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
            logger.info(
                "RiskAgent: identified %d risks (%d dependency gaps), forecast='%s'",
                len(identified_risks),
                len(dependency_gaps),
                delivery_forecast["status"],
            )
            return result

        except Exception as exc:
            logger.error("RiskAgent.run() failed: %s", exc, exc_info=True)
            return {
                "status": "error",
                "message": f"Risk detection failed: {exc}",
                "agent": "RiskAgent",
                "identified_risks": [],
                "dependency_gaps": [],
                "delivery_forecast": {
                    "status": "Error",
                    "challenges": [],
                    "explanation": f"Risk detection failed: {exc}",
                    "available": False,
                    "confidence": "Insufficient Data",
                    "on_time_probability": None,
                },
                "recommendations": [],
                "source_documents": [],
            }
