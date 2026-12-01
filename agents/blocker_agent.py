"""
agents/blocker_agent.py
------------------------
Agent 3: Blocker and Action Item Identification Agent.

Identifies project blockers, unresolved issues, pending vs confirmed
decisions, assigned/unassigned action items, deadlines, and recommended
next actions from RAG-retrieved documents (meeting notes, progress
reports, task lists, etc.).

Strict grounding rules:
  - Never invents person names or deadlines.
  - Shows "Not assigned" when no responsible person is specified.
  - Shows "Not specified" when no deadline is specified.
  - Distinguishes pending decisions from confirmed decisions.
"""

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List

from agents.base_agent import BaseAgent

logger = logging.getLogger(__name__)

NOT_ASSIGNED = "Not assigned"
DEADLINE_NOT_SPECIFIED = "Not specified"

BLOCKER_QUERIES = [
    "blocker blocked impediment showstopper cannot proceed stuck",
    "unresolved issue open problem escalated pending resolution",
    "pending decision awaiting approval sign-off TBD to be decided",
    "confirmed decision agreed approved finalized resolved",
    "action item task assigned to owner responsible follow up",
    "deadline due date priority status progress report meeting notes",
]

BLOCKER_KW = [
    "blocker", "blocked", "impediment", "showstopper", "stuck", "cannot proceed",
    "unable to proceed", "halted", "waiting on", "awaiting access", "awaiting credentials",
]
UNRESOLVED_KW = [
    "unresolved", "open issue", "open question", "still investigating", "not resolved",
    "pending resolution", "reopened", "unanswered", "ongoing issue", "escalated",
]
PENDING_DECISION_KW = [
    "pending decision", "awaiting approval", "needs sign-off", "needs signoff",
    "to be decided", "tbd", "undecided", "decision needed", "approval pending",
    "awaiting confirmation", "open decision", "pending sign-off",
]
CONFIRMED_DECISION_KW = [
    "decided", "approved", "agreed", "confirmed", "signed off", "sign-off completed",
    "finalized", "finalised", "resolved that", "decision:",
]
ACTION_KW = [
    "action item", "action:", "todo", "to-do", "follow up", "follow-up",
    "assigned to", "owner:", "responsible:", "prepare ", "schedule ",
    "complete ", "update ", "submit ", "configure ", "finalize ", "send ",
    "review ", "share ", "create ", "fix ", "resolve ", "verify ",
]

DEADLINE_PATTERNS = [
    re.compile(r"\b(?:by|due|deadline|before|until|target)\s*[:\-]?\s*(\d{4}-\d{2}-\d{2})\b", re.IGNORECASE),
    re.compile(r"\b(?:by|due|deadline|before|until)\s+([A-Z][a-z]+\s+\d{1,2}(?:,\s*\d{4})?)", re.IGNORECASE),
    re.compile(r"\b(?:by|due|deadline|before|until)\s+(Friday|Monday|Tuesday|Wednesday|Thursday|next week|end of week|EOW|EOD|sprint \d+|Q[1-4]\s*\d{0,4})\b", re.IGNORECASE),
    re.compile(r"\b(\d{4}-\d{2}-\d{2})\b"),
]

OWNER_PATTERNS = [
    re.compile(r"(?i:assigned\s+to|owner|responsible|assignee)\s*[:\-]\s*([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?(?:\s+Team)?)"),
    re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(?:will|to|must|should)\s+(?:prepare|send|update|resolve|fix|review|configure|schedule|share|finalize|create|verify|complete|follow\s+up)\b"),
]

NON_PERSON_TOKENS = {
    "the", "this", "that", "it", "we", "they", "team", "system", "project",
    "application", "dashboard", "flask", "faiss", "api", "not", "none", "tbd",
    "pending", "action", "blocker", "issue", "decision", "document", "client",
}


def _extract_deadline(text: str, kv: Dict[str, str] = None) -> str:
    if kv:
        for key in ("deadline", "due_date", "target_date", "due"):
            val = kv.get(key, "").strip()
            if val and val.lower() not in ("nan", "none", "tbd", "", "n/a"):
                return val
    for pattern in DEADLINE_PATTERNS:
        match = pattern.search(text)
        if match:
            return match.group(1).strip()
    return DEADLINE_NOT_SPECIFIED


def _extract_owner(text: str, kv: Dict[str, str] = None) -> str:
    if kv:
        for key in ("assigned_to", "owner", "assignee", "responsible", "lead"):
            val = kv.get(key, "").strip()
            if val and val.lower() not in ("nan", "none", "tbd", "unassigned", "", "n/a"):
                return val
    for pattern in OWNER_PATTERNS:
        match = pattern.search(text)
        if match:
            candidate = match.group(1).strip().rstrip(".,;:")
            first_word = candidate.split()[0].lower()
            if first_word not in NON_PERSON_TOKENS and len(candidate) >= 2:
                return candidate
    return NOT_ASSIGNED


def _classify_priority(text: str, kv: Dict[str, str] = None) -> str:
    if kv and kv.get("priority"):
        p = kv["priority"].strip().lower()
        if "high" in p or "crit" in p or "p1" in p:
            return "High"
        if "low" in p or "p3" in p:
            return "Low"
        if "med" in p or "p2" in p:
            return "Medium"
    lower = text.lower()
    if any(k in lower for k in ("critical", "urgent", "high priority", "asap", "immediately", "showstopper", "blocked")):
        return "High"
    if any(k in lower for k in ("low priority", "minor", "nice to have", "when possible")):
        return "Low"
    return "Medium"


def _classify_status(text: str, kv: Dict[str, str] = None) -> str:
    if kv and kv.get("status"):
        raw = kv["status"].strip().replace("_", " ").title()
        return raw
    lower = text.lower()
    if any(k in lower for k in ("blocked", "halted", "stuck")):
        return "Blocked"
    if any(k in lower for k in ("in progress", "ongoing", "working on")):
        return "In Progress"
    if any(k in lower for k in ("completed", "done", "closed", "resolved")):
        return "Completed"
    if any(k in lower for k in ("pending", "awaiting", "tbd")):
        return "Pending"
    return "Open"


class BlockerAgent(BaseAgent):
    """
    Agent 3: Extracts blockers, unresolved issues, pending vs confirmed
    decisions, action items, and recommended next actions from RAG chunks.
    """

    def run(self, config: Dict[str, Any] = None) -> Dict[str, Any]:
        """Run blocker, decision, and action-item extraction."""
        try:
            self._ensure_loaded()

            if self._store.vector_count == 0:
                resp = self._empty_store_response("BlockerAgent")
                resp.update({
                    "blockers": [],
                    "unresolved_issues": [],
                    "pending_decisions": [],
                    "confirmed_decisions": [],
                    "action_items": [],
                    "recommended_next_actions": [],
                    "source_documents": [],
                })
                return resp

            chunks = self.retrieve_multi(BLOCKER_QUERIES, top_k_each=12)
            if not chunks:
                return {
                    "status": "ok",
                    "blockers": [],
                    "unresolved_issues": [],
                    "pending_decisions": [],
                    "confirmed_decisions": [],
                    "action_items": [],
                    "recommended_next_actions": [],
                    "source_documents": [],
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "message": "No blockers or action items found in uploaded documents.",
                }

            source_docs = set()
            blockers: List[Dict[str, Any]] = []
            unresolved_issues: List[Dict[str, Any]] = []
            pending_decisions: List[Dict[str, Any]] = []
            confirmed_decisions: List[Dict[str, Any]] = []
            action_items: List[Dict[str, Any]] = []

            seen = {
                "blocker": set(),
                "issue": set(),
                "pending_dec": set(),
                "confirmed_dec": set(),
                "action": set(),
            }

            for chunk in chunks:
                src = chunk.get("source_file", "unknown")
                source_docs.add(src)
                units = self.extract_candidate_units(chunk)

                for unit in units:
                    text = unit["text"]
                    lower = text.lower()
                    section = unit.get("section", "").lower()
                    kv = self.parse_kv_row(text) if unit["kind"] == "csv" else None
                    evidence = unit["chunk_text"][:280].strip()
                    key = self._normalise_key(text)
                    if not key:
                        continue

                    owner = _extract_owner(text, kv=kv)
                    deadline = _extract_deadline(text, kv=kv)
                    priority = _classify_priority(text, kv=kv)
                    status = _classify_status(text, kv=kv)

                    # 1. Blockers
                    is_blocker = (
                        any(kw in lower for kw in BLOCKER_KW)
                        or "blocker" in section
                        or (kv and "blocked" in kv.get("status", "").lower())
                    )
                    if is_blocker and key not in seen["blocker"]:
                        seen["blocker"].add(key)
                        blockers.append({
                            "description": text,
                            "severity": priority,
                            "status": status if status != "Open" else "Blocked",
                            "owner": owner,
                            "source_document": src,
                            "evidence": evidence,
                        })

                    # 2. Unresolved issues
                    is_unresolved = (
                        any(kw in lower for kw in UNRESOLVED_KW)
                        or "unresolved" in section
                        or "open issue" in section
                    )
                    if is_unresolved and key not in seen["issue"]:
                        seen["issue"].add(key)
                        unresolved_issues.append({
                            "description": text,
                            "status": "Unresolved",
                            "owner": owner,
                            "source_document": src,
                            "evidence": evidence,
                        })

                    # 3. Pending vs Confirmed decisions
                    is_pending_dec = (
                        any(kw in lower for kw in PENDING_DECISION_KW)
                        or "pending decision" in section
                    )
                    is_confirmed_dec = (
                        not is_pending_dec
                        and (
                            any(kw in lower for kw in CONFIRMED_DECISION_KW)
                            or "confirmed decision" in section
                            or "decisions made" in section
                        )
                    )
                    if is_pending_dec and key not in seen["pending_dec"]:
                        seen["pending_dec"].add(key)
                        pending_decisions.append({
                            "description": text,
                            "decision_status": "pending",
                            "owner": owner,
                            "source_document": src,
                            "evidence": evidence,
                        })
                    elif is_confirmed_dec and key not in seen["confirmed_dec"]:
                        seen["confirmed_dec"].add(key)
                        confirmed_decisions.append({
                            "description": text,
                            "decision_status": "confirmed",
                            "owner": owner,
                            "source_document": src,
                            "evidence": evidence,
                        })

                    # 4. Action items
                    is_action = (
                        any(kw in lower for kw in ACTION_KW)
                        or "action" in section
                        or "next step" in section
                        or (kv is not None and ("task_name" in kv or "task" in kv or "action" in kv))
                    )
                    if is_action and key not in seen["action"]:
                        seen["action"].add(key)
                        desc = text
                        if kv and (kv.get("task_name") or kv.get("task")):
                            t_name = kv.get("task_name") or kv.get("task")
                            notes = kv.get("notes", "")
                            desc = f"{t_name}" + (f" — {notes}" if notes and notes.lower() != "nan" else "")
                        action_items.append({
                            "description": desc,
                            "assigned_to": owner,
                            "deadline": deadline,
                            "priority": priority,
                            "status": status,
                            "source_document": src,
                            "evidence": evidence,
                        })

            # Recommended next actions grounded in extracted blockers/decisions/actions
            next_actions: List[str] = []
            for blk in blockers[:3]:
                next_actions.append(
                    f"Unblock ({blk['source_document']}): {blk['description'][:120]} "
                    f"[Owner: {blk['owner']}]"
                )
            for dec in pending_decisions[:3]:
                next_actions.append(
                    f"Resolve pending decision ({dec['source_document']}): {dec['description'][:120]}"
                )
            unassigned_count = sum(1 for a in action_items if a["assigned_to"] == NOT_ASSIGNED)
            if unassigned_count > 0:
                next_actions.append(
                    f"Assign owners to {unassigned_count} unassigned action item(s) identified in project documents."
                )
            no_deadline_count = sum(1 for a in action_items if a["deadline"] == DEADLINE_NOT_SPECIFIED)
            if no_deadline_count > 0:
                next_actions.append(
                    f"Confirm target deadlines for {no_deadline_count} action item(s) missing due dates."
                )

            result = {
                "status": "ok",
                "blockers": blockers[:15],
                "unresolved_issues": unresolved_issues[:12],
                "pending_decisions": pending_decisions[:12],
                "confirmed_decisions": confirmed_decisions[:10],
                "action_items": action_items[:20],
                "recommended_next_actions": next_actions[:8],
                "source_documents": sorted(source_docs),
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
            logger.info(
                "BlockerAgent: blockers=%d, issues=%d, pending_decisions=%d, action_items=%d",
                len(result["blockers"]),
                len(result["unresolved_issues"]),
                len(result["pending_decisions"]),
                len(result["action_items"]),
            )
            return result

        except Exception as exc:
            logger.error("BlockerAgent.run() failed: %s", exc, exc_info=True)
            return {
                "status": "error",
                "message": f"Blocker identification failed: {exc}",
                "agent": "BlockerAgent",
                "blockers": [],
                "unresolved_issues": [],
                "pending_decisions": [],
                "confirmed_decisions": [],
                "action_items": [],
                "recommended_next_actions": [],
                "source_documents": [],
            }
