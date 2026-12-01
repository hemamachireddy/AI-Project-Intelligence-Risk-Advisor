# Agent Design Document
## AI Project Intelligence & Risk Advisor — Future Multi-Agent Architecture

> **Milestone Note:** This document describes agents that will be implemented in future milestones.
> Milestone 1 delivers the document ingestion and RAG foundation. The agents below depend on
> that foundation and will query the FAISS vector store built in Milestone 1.

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Shared Data Interfaces](#2-shared-data-interfaces)
3. [Agent 1 — Scope & Deliverable Extraction Agent](#3-agent-1--scope--deliverable-extraction-agent)
4. [Agent 2 — Risk Detection & Delivery Forecasting Agent](#4-agent-2--risk-detection--delivery-forecasting-agent)
5. [Agent 3 — Blocker & Action Item Identification Agent](#5-agent-3--blocker--action-item-identification-agent)
6. [Agent 4 — Documentation Generation Agent](#6-agent-4--documentation-generation-agent)
7. [Module 5 — Project Health Scoring Module](#7-module-5--project-health-scoring-module)
8. [Inter-Agent Communication Patterns](#8-inter-agent-communication-patterns)
9. [Integration with Existing System](#9-integration-with-existing-system)
10. [Future API Endpoints](#10-future-api-endpoints)

---

## 1. Architecture Overview

The multi-agent layer sits above the RAG pipeline established in Milestone 1. Each agent issues
semantic queries to the FAISS vector store, retrieves relevant text chunks, and applies
domain-specific logic to produce structured outputs. Agents are loosely coupled: they communicate
through well-defined data contracts rather than direct method calls, which allows each agent to be
developed, tested, and deployed independently.

```
┌─────────────────────────────────────────────────────────────────┐
│                     Flask API Layer                             │
│          (new endpoints added in future milestones)             │
└──────────┬──────────────┬──────────────┬────────────────────────┘
           │              │              │
           ▼              ▼              ▼
    ┌─────────────┐ ┌───────────────┐ ┌──────────────────────┐
    │  Scope &    │ │  Risk &       │ │  Blocker & Action    │
    │ Deliverable │ │  Forecasting  │ │  Item Identification │
    │   Agent     │ │    Agent      │ │       Agent          │
    └──────┬──────┘ └──────┬────────┘ └──────────┬───────────┘
           │               │                      │
           └───────────────┴──────────────────────┘
                           │  structured outputs
                           ▼
              ┌────────────────────────┐
              │  Project Health        │
              │  Scoring Module        │
              └────────────┬───────────┘
                           │
                           ▼
              ┌────────────────────────┐
              │  Documentation         │
              │  Generation Agent      │
              └────────────────────────┘
                           │
           ┌───────────────┴──────────────────────┐
           ▼                                       ▼
  ┌─────────────────┐                  ┌───────────────────────┐
  │  FAISS Vector   │                  │  data/vector_store/   │
  │  Store (rag/)   │◄────────────────►│  faiss.index          │
  │                 │                  │  metadata.json        │
  └─────────────────┘                  └───────────────────────┘
```

All agents inherit from a common `BaseAgent` interface (to be defined in `agents/base_agent.py`):

```python
# agents/base_agent.py  (future implementation)
from abc import ABC, abstractmethod
from typing import Any, Dict, List
from rag.vector_store import VectorStore

class BaseAgent(ABC):
    """
    Abstract base class for all project intelligence agents.
    Each concrete agent receives a VectorStore reference and implements run().
    """

    def __init__(self, vector_store: VectorStore):
        self.vector_store = vector_store

    @abstractmethod
    def run(self, query_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the agent's primary task.

        Args:
            query_context: Agent-specific parameters (document IDs, query strings, etc.)

        Returns:
            Structured result dict (shape defined per agent below).
        """
        ...

    def query(self, query_text: str, top_k: int = 10) -> List[Dict]:
        """
        Convenience wrapper: encodes query_text and retrieves top_k nearest chunks
        from the vector store. Returns a list of metadata dicts with 'chunk_text'.
        """
        ...
```

---

## 2. Shared Data Interfaces

All agents consume and produce data using the type contracts established in `models.py` plus
the agent-specific output schemas defined in each agent section below.

### 2.1 Existing Types (from `models.py`)

| Type | Key Fields | Used By |
|------|-----------|---------|
| `DocumentRecord` | `document_id`, `original_filename`, `file_type`, `extracted_text`, `upload_timestamp`, `processing_status`, `error_message` | All agents — primary unit of document identity |
| `Chunk` | `document_id`, `source_file`, `chunk_index`, `text` | Intermediate type; agents receive chunks via RAG retrieval |
| `Embedding` | `document_id`, `source_file`, `chunk_index`, `chunk_text`, `vector` | Vector store internals; agents retrieve `chunk_text` from metadata |

### 2.2 Vector Store Query Interface

Agents query the FAISS store via a `query()` method that will be implemented on `VectorStore`:

```python
# rag/vector_store.py  (future addition)
def query(self, query_vector: List[float], top_k: int = 10) -> List[Dict[str, Any]]:
    """
    Returns the top_k most similar metadata entries.
    Each entry contains: document_id, source_file, chunk_index, chunk_text.
    """
```

Agents embed their query string with `EmbeddingGenerator`, then call `vector_store.query()`.
This keeps the LLM/embedding concern separate from the retrieval concern.

### 2.3 New Output Types (future `models.py` additions)

```python
# models.py  (additions in future milestones)
from typing import TypedDict, List, Optional

class ScopeRecord(TypedDict):
    document_id:   str
    objectives:    List[str]        # High-level project goals
    deliverables:  List[str]        # Concrete outputs to be produced
    milestones:    List[dict]       # [{"name": str, "due_date": str, "status": str}]
    generated_at:  str              # ISO 8601 timestamp

class RiskItem(TypedDict):
    risk_id:       str
    description:   str
    severity:      str              # "low" | "medium" | "high" | "critical"
    likelihood:    str              # "low" | "medium" | "high"
    impact:        str
    mitigation:    str
    source_chunks: List[str]        # chunk_text snippets that surfaced this risk

class ForecastRecord(TypedDict):
    document_id:        str
    on_time_probability: float      # 0.0 – 1.0
    estimated_delay_days: int
    confidence:         str         # "low" | "medium" | "high"
    reasoning:          str

class BlockerItem(TypedDict):
    blocker_id:    str
    description:   str
    priority:      str              # "critical" | "high" | "medium" | "low"
    assignee:      Optional[str]
    due_date:      Optional[str]
    status:        str              # "open" | "in_progress" | "resolved"
    source_chunks: List[str]

class ActionItem(TypedDict):
    action_id:     str
    description:   str
    owner:         Optional[str]
    deadline:      Optional[str]
    status:        str              # "pending" | "in_progress" | "done"
    source_chunks: List[str]

class HealthScore(TypedDict):
    score:              int         # 0 – 100
    grade:              str         # "A" | "B" | "C" | "D" | "F"
    risk_score:         int         # 0 – 100 sub-score
    blocker_score:      int
    milestone_score:    int
    sentiment_score:    int
    trend:              str         # "improving" | "stable" | "declining"
    computed_at:        str         # ISO 8601 timestamp
    breakdown:          dict        # detailed sub-metric values
```

---

## 3. Agent 1 — Scope & Deliverable Extraction Agent

### 3.1 Purpose

Automatically extracts project scope, deliverables, milestones, and objectives from uploaded
project documents (proposals, SRS documents, statements of work). The goal is to give project
managers an instant structured summary the moment documents are uploaded, eliminating the need
to manually read and parse lengthy proposals.

### 3.2 Planned Location

```
agents/scope_extraction_agent.py
```

### 3.3 Inputs

| Input | Type | Source |
|-------|------|--------|
| `document_ids` | `List[str]` | Caller — which documents to analyse |
| `query_context` | `Dict` | Optional hints (e.g., "focus on deliverables only") |
| RAG retrieval results | `List[Dict]` — chunk metadata | FAISS vector store via `BaseAgent.query()` |

Recommended query strings for retrieval:

- `"project objectives goals vision mission"`
- `"deliverables outputs products milestones"`
- `"project phases timeline schedule due date"`
- `"scope inclusions exclusions boundaries"`

### 3.4 Outputs

Returns a `ScopeRecord` per document:

```json
{
  "document_id": "a1b2c3d4",
  "objectives": [
    "Deliver a cloud-native ERP system by Q4 2025",
    "Migrate legacy data warehouse with zero data loss"
  ],
  "deliverables": [
    "System Design Document",
    "Working API layer with 95% test coverage",
    "User Acceptance Testing report"
  ],
  "milestones": [
    { "name": "Phase 1 Kickoff",      "due_date": "2025-02-01", "status": "unknown" },
    { "name": "Alpha Release",        "due_date": "2025-05-15", "status": "unknown" },
    { "name": "Production Go-Live",   "due_date": "2025-10-01", "status": "unknown" }
  ],
  "generated_at": "2025-07-15T09:30:00Z"
}
```

### 3.5 Interaction Pattern

```
1. Caller invokes ScopeExtractionAgent.run({"document_ids": ["a1b2c3d4"]})
2. Agent embeds scope-related query strings
3. Agent calls vector_store.query() with each embedding, filtering by document_id
4. Agent collects relevant chunk_text snippets
5. Agent sends chunks + extraction prompt to LLM (future: OpenAI / local model)
6. Agent parses LLM response into ScopeRecord structure
7. Agent returns ScopeRecord to caller (Flask route caches and returns as JSON)
```

### 3.6 Integration Points with Other Agents

- **Project Health Scoring Module** consumes `milestones` from `ScopeRecord` to compute
  the milestone progress sub-score.
- **Documentation Generation Agent** uses `ScopeRecord` as input for the Executive Summary
  and Project Status Report templates.
- **Risk Detection Agent** cross-references `deliverables` to flag risks tied to specific outputs.

### 3.7 Document Type Affinity

| Document Type | Expected Relevance |
|---------------|--------------------|
| Project Proposal | Very High — primary source of scope and objectives |
| SRS / Requirements Document | High — deliverables and functional scope |
| Meeting Notes | Medium — scope changes and decisions |
| Progress Reports | Low — may contain scope change requests |
| CSV / Task Lists | Low — may contain milestone data |

---

## 4. Agent 2 — Risk Detection & Delivery Forecasting Agent

### 4.1 Purpose

Scans uploaded project documents to identify risks, dependencies, and schedule threats.
Produces a prioritised risk registry and uses document evidence to forecast the probability
of on-time delivery. The agent surfaces hidden risks buried in meeting notes and progress
reports that a project manager might not notice when reviewing documents manually.

### 4.2 Planned Location

```
agents/risk_detection_agent.py
```

### 4.3 Inputs

| Input | Type | Source |
|-------|------|--------|
| `document_ids` | `List[str]` | Caller |
| `scope_record` | `ScopeRecord` (optional) | Output of Scope Extraction Agent |
| RAG retrieval results | `List[Dict]` — chunk metadata | FAISS vector store |

Recommended query strings for retrieval:

- `"risk issue concern problem delay threat vulnerability"`
- `"dependency blocked waiting on external vendor"`
- `"schedule slippage timeline delay overdue late"`
- `"budget overrun cost increase resource constraint"`
- `"assumption constraint limitation caveat"`

### 4.4 Outputs

Returns a dict containing a risk registry and a delivery forecast:

```json
{
  "risk_registry": [
    {
      "risk_id": "RSK-001",
      "description": "Third-party API dependency has no SLA guarantee",
      "severity": "high",
      "likelihood": "medium",
      "impact": "Integration phase may slip by 3–4 weeks",
      "mitigation": "Negotiate SLA or implement fallback mock service",
      "source_chunks": ["The payment gateway API does not provide uptime guarantees..."]
    }
  ],
  "forecast": {
    "document_id": "b2c3d4e5",
    "on_time_probability": 0.62,
    "estimated_delay_days": 18,
    "confidence": "medium",
    "reasoning": "Two high-severity risks identified with no documented mitigation plans."
  }
}
```

### 4.5 Risk Scoring Logic

Each risk is scored on two axes — severity and likelihood — using keyword signals from the
retrieved chunks. The agent maps natural-language phrases to score categories:

| Phrase Signal | Severity | Likelihood |
|---------------|----------|------------|
| "critical", "showstopper", "must resolve" | critical | high |
| "significant concern", "major risk" | high | high |
| "potential issue", "may affect" | medium | medium |
| "minor", "low impact", "unlikely" | low | low |

Delivery probability is computed from the weighted risk count:

```
on_time_probability = 1.0 - (Σ risk_weight_i / total_weight_budget)
risk_weight: critical=0.30, high=0.15, medium=0.07, low=0.02
total_weight_budget = 1.0  (clamped at 0.0 minimum)
```

### 4.6 Interaction Pattern

```
1. Caller invokes RiskDetectionAgent.run({"document_ids": [...], "scope_record": ...})
2. Agent retrieves risk-related chunks from vector store
3. Agent sends chunks + risk extraction prompt to LLM
4. Agent parses response into List[RiskItem]
5. Agent applies scoring logic to assign severity and likelihood
6. Agent computes ForecastRecord from aggregated risk weights
7. Agent returns {risk_registry, forecast}
```

### 4.7 Integration Points with Other Agents

- **Project Health Scoring Module** ingests `risk_registry` to compute the `risk_score`
  sub-metric (critical and high risks are heavily penalised).
- **Documentation Generation Agent** uses `risk_registry` to auto-generate Risk Summary reports.
- **Scope Extraction Agent** optionally provides `deliverables` so the Risk Agent can flag
  deliverable-specific risks.

---

## 5. Agent 3 — Blocker & Action Item Identification Agent

### 5.1 Purpose

Extracts concrete blockers, action items, and decisions from meeting notes and status reports.
Blockers are impediments that must be resolved before work can progress; action items are
discrete tasks assigned to individuals. This agent turns unstructured narrative text into an
actionable task tracker automatically.

### 5.2 Planned Location

```
agents/blocker_agent.py
```

### 5.3 Inputs

| Input | Type | Source |
|-------|------|--------|
| `document_ids` | `List[str]` | Caller — typically meeting notes and progress reports |
| `query_context` | `Dict` | Optional date range filter or assignee filter |
| RAG retrieval results | `List[Dict]` — chunk metadata | FAISS vector store |

Recommended query strings for retrieval:

- `"blocker blocked waiting on dependency impediment"`
- `"action item task assigned to owner responsible"`
- `"decision agreed resolved approved next steps"`
- `"follow up by deadline due date pending"`
- `"escalation critical unresolved issue"`

### 5.4 Outputs

Returns a dict containing prioritised blockers and action items:

```json
{
  "blockers": [
    {
      "blocker_id": "BLK-001",
      "description": "Awaiting security sign-off on the data encryption approach",
      "priority": "critical",
      "assignee": "Security Team",
      "due_date": "2025-07-20",
      "status": "open",
      "source_chunks": ["The security review is pending. Without sign-off we cannot..."]
    }
  ],
  "action_items": [
    {
      "action_id": "ACT-001",
      "description": "Share updated architecture diagram with client",
      "owner": "Alice",
      "deadline": "2025-07-18",
      "status": "pending",
      "source_chunks": ["Alice to send the revised architecture diagram by Friday..."]
    }
  ]
}
```

### 5.5 Priority Classification Logic

Blockers are prioritised using the following signals extracted from chunk text:

| Signal | Priority |
|--------|----------|
| "critical", "urgent", "ASAP", "showstopper", blocks a milestone | critical |
| "high priority", "must resolve this sprint", blocks multiple tasks | high |
| "needs attention", "follow up required" | medium |
| "minor", "nice to have", "when possible" | low |

Blockers without an explicit priority signal default to `"medium"`.

### 5.6 Interaction Pattern

```
1. Caller invokes BlockerAgent.run({"document_ids": ["meeting_notes_id", ...]})
2. Agent retrieves blocker and action item chunks from vector store
3. Agent deduplicates similar chunks (cosine similarity > 0.92 → merge)
4. Agent sends deduplicated chunks + extraction prompt to LLM
5. Agent parses LLM response into List[BlockerItem] and List[ActionItem]
6. Agent applies priority classification logic
7. Agent sorts blockers by priority (critical → high → medium → low)
8. Agent returns {blockers, action_items}
```

### 5.7 Integration Points with Other Agents

- **Project Health Scoring Module** uses `len(open_critical_blockers)` and
  `len(open_high_blockers)` to compute the `blocker_score` sub-metric.
- **Documentation Generation Agent** uses blocker and action item lists to populate
  Status Report and Blocker Summary templates.

---

## 6. Agent 4 — Documentation Generation Agent

### 6.1 Purpose

Auto-generates structured project documentation from the indexed knowledge base. Rather than
requiring a project manager to manually draft reports, this agent composes professional documents
by synthesising outputs from the other agents and querying the vector store directly. It supports
multiple report templates and can produce output in Markdown or PDF format.

### 6.2 Planned Location

```
agents/documentation_agent.py
```

### 6.3 Supported Report Templates

| Template ID | Report Name | Primary Inputs |
|-------------|-------------|---------------|
| `exec_summary` | Executive Summary | `ScopeRecord`, `HealthScore` |
| `status_report` | Weekly/Monthly Status Report | `ScopeRecord`, `RiskItem[]`, `BlockerItem[]`, `ActionItem[]` |
| `risk_summary` | Risk Summary Report | `RiskItem[]`, `ForecastRecord` |
| `blocker_report` | Blocker & Action Item Report | `BlockerItem[]`, `ActionItem[]` |
| `full_project_brief` | Full Project Intelligence Brief | All agent outputs |

### 6.4 Inputs

| Input | Type | Source |
|-------|------|--------|
| `template_id` | `str` | Caller |
| `scope_record` | `ScopeRecord` (optional) | Scope Extraction Agent |
| `risk_registry` | `List[RiskItem]` (optional) | Risk Detection Agent |
| `forecast` | `ForecastRecord` (optional) | Risk Detection Agent |
| `blockers` | `List[BlockerItem]` (optional) | Blocker Agent |
| `action_items` | `List[ActionItem]` (optional) | Blocker Agent |
| `health_score` | `HealthScore` (optional) | Health Scoring Module |
| `output_format` | `str` | `"markdown"` \| `"pdf"` |
| RAG retrieval results | `List[Dict]` — chunk metadata | FAISS vector store (for direct evidence) |

### 6.5 Outputs

```json
{
  "template_id": "status_report",
  "output_format": "markdown",
  "content": "# Project Status Report\n\n## Executive Summary\n...",
  "word_count": 850,
  "generated_at": "2025-07-15T10:00:00Z",
  "source_document_ids": ["a1b2c3d4", "b2c3d4e5"]
}
```

For PDF output, `content` will be replaced by a `file_path` pointing to the generated file
in `data/reports/`.

### 6.6 Interaction Pattern

```
1. Caller invokes DocumentationAgent.run({template_id, agent_outputs, output_format})
2. Agent selects the matching Jinja2 template from agents/templates/
3. Agent queries vector store for any supplementary evidence needed by the template
4. Agent merges structured agent outputs with retrieved evidence snippets
5. Agent renders the Jinja2 template with merged data
6. If output_format == "pdf": Agent converts rendered Markdown to PDF via WeasyPrint
7. Agent returns the generated document content or file path
```

### 6.7 Template Architecture

```
agents/
└── templates/
    ├── exec_summary.md.j2
    ├── status_report.md.j2
    ├── risk_summary.md.j2
    ├── blocker_report.md.j2
    └── full_project_brief.md.j2
```

Each Jinja2 template uses standard `{{ variable }}` syntax and receives the merged context dict.

### 6.8 Integration Points with Other Agents

The Documentation Generation Agent is a consumer of all other agents. It does not feed outputs
back to other agents — it is the terminal node in the agent pipeline.

---

## 7. Module 5 — Project Health Scoring Module

### 7.1 Purpose

Computes a single 0–100 health score that reflects the overall state of a project. The score
aggregates signals from all other agents: risk levels, open blocker counts, milestone progress,
and sentiment analysis of recent documents. It also tracks score trend over time so project
managers can see whether the project is improving or declining.

### 7.2 Planned Location

```
agents/health_scoring.py
```

### 7.3 Inputs

| Input | Type | Source |
|-------|------|--------|
| `risk_registry` | `List[RiskItem]` | Risk Detection Agent |
| `forecast` | `ForecastRecord` | Risk Detection Agent |
| `blockers` | `List[BlockerItem]` | Blocker Agent |
| `scope_record` | `ScopeRecord` | Scope Extraction Agent |
| `previous_score` | `HealthScore` (optional) | Stored from last run — for trend calculation |
| RAG retrieval results | `List[Dict]` | FAISS — for direct sentiment sampling |

### 7.4 Scoring Formula

The overall score is a weighted average of four sub-scores, each normalised to 0–100:

| Sub-Score | Weight | Computation |
|-----------|--------|-------------|
| `risk_score` | 35% | `100 − (critical×30 + high×15 + medium×7 + low×2)`, clamped to [0, 100] |
| `blocker_score` | 30% | `100 − (critical_blockers×20 + high_blockers×10 + medium_blockers×5)`, clamped to [0, 100] |
| `milestone_score` | 25% | `(completed_milestones / total_milestones) × 100`, or 50 if no milestone data |
| `sentiment_score` | 10% | Average positivity of recent document chunks, mapped to 0–100 |

```
overall_score = round(
    0.35 × risk_score +
    0.30 × blocker_score +
    0.25 × milestone_score +
    0.10 × sentiment_score
)
```

Grade thresholds:

| Score Range | Grade | Meaning |
|-------------|-------|---------|
| 85–100 | A | On track, minimal risk |
| 70–84 | B | Minor concerns, manageable |
| 55–69 | C | Moderate risk, attention required |
| 40–54 | D | High risk, intervention recommended |
| 0–39 | F | Critical — project in danger |

### 7.5 Trend Calculation

If a `previous_score` is provided, the trend is determined by the delta:

| Delta | Trend |
|-------|-------|
| ≥ +5 points | improving |
| –4 to +4 points | stable |
| ≤ –5 points | declining |

### 7.6 Outputs

```json
{
  "score": 71,
  "grade": "B",
  "risk_score": 65,
  "blocker_score": 80,
  "milestone_score": 75,
  "sentiment_score": 68,
  "trend": "stable",
  "computed_at": "2025-07-15T10:15:00Z",
  "breakdown": {
    "critical_risks": 0,
    "high_risks": 2,
    "open_critical_blockers": 0,
    "open_high_blockers": 1,
    "milestones_completed": 3,
    "milestones_total": 4,
    "on_time_probability": 0.62
  }
}
```

### 7.7 Interaction Pattern

```
1. Orchestrator runs all upstream agents (Scope, Risk, Blocker)
2. Orchestrator invokes HealthScoringModule.run({risk_registry, blockers, scope_record, ...})
3. Module computes each sub-score from structured inputs
4. Module queries vector store for 20 recent chunks for sentiment sampling
5. Module applies scoring formula to produce overall score
6. Module computes trend vs. previous score (if available)
7. Module returns HealthScore
8. Flask route caches HealthScore for dashboard display
```

### 7.8 Integration Points with Other Agents

The Health Scoring Module is an aggregator — it consumes outputs from all agents but feeds
its `HealthScore` output to:

- **Documentation Generation Agent** — `HealthScore` is included in Executive Summaries
  and Full Project Briefs.
- **Flask Dashboard** — `HealthScore` powers the real-time health widget on the dashboard.

---

## 8. Inter-Agent Communication Patterns

### 8.1 Sequential Orchestration (Default Pattern)

For a full analysis request, agents run in sequence. Each agent's output feeds the next:

```
Upload trigger
     │
     ▼
ScopeExtractionAgent.run()
     │  ScopeRecord
     ▼
RiskDetectionAgent.run(scope_record=...)
     │  {risk_registry, forecast}
     ▼
BlockerAgent.run()
     │  {blockers, action_items}
     ▼
HealthScoringModule.run(risk_registry, blockers, scope_record)
     │  HealthScore
     ▼
DocumentationAgent.run(all outputs, template_id="full_project_brief")
     │  Generated report
     ▼
Flask response / Dashboard update
```

### 8.2 Partial / On-Demand Pattern

Individual agents can also be invoked independently for specific use cases:

| Use Case | Agents Invoked |
|----------|---------------|
| "What are the risks in this document?" | RiskDetectionAgent only |
| "Generate a status report" | DocumentationAgent + any cached prior outputs |
| "Show me open blockers" | BlockerAgent only |
| "What is the project scope?" | ScopeExtractionAgent only |
| "Refresh health score" | All agents (re-run full pipeline) |

### 8.3 Caching Strategy

Agent outputs are expensive (LLM calls + vector queries). Outputs will be cached per document set:

```python
# Planned cache key pattern
cache_key = f"{sorted(document_ids)}:{agent_name}:{timestamp_bucket}"
```

Cache TTL defaults to 1 hour. The cache is invalidated automatically when new documents
are uploaded (new `DocumentRecord` IDs detected).

---

## 9. Integration with Existing System

### 9.1 Vector Store Integration

All agents use the existing `VectorStore` class from `rag/vector_store.py`. A `query()` method
will be added to `VectorStore` in a future milestone. No changes to the Milestone 1 `add()`,
`save()`, or `load()` interfaces are required.

```python
# rag/vector_store.py  (future addition — non-breaking)
def query(self, query_vector: List[float], top_k: int = 10) -> List[Dict[str, Any]]:
    distances, indices = self._index.search(
        np.array([query_vector], dtype=np.float32), top_k
    )
    results = []
    for idx in indices[0]:
        if idx != -1:
            results.append(self._metadata[idx])
    return results
```

### 9.2 EmbeddingGenerator Integration

Agents reuse the existing `EmbeddingGenerator` from `rag/embeddings.py` to encode query strings.
The model instance is shared (loaded once at application startup) to avoid repeated expensive
model loading.

### 9.3 Flask Route Integration

New API endpoints will be added to `routes/api.py` in future milestones:

| Method | Endpoint | Agent |
|--------|----------|-------|
| `POST` | `/api/analyse/scope` | ScopeExtractionAgent |
| `POST` | `/api/analyse/risks` | RiskDetectionAgent |
| `POST` | `/api/analyse/blockers` | BlockerAgent |
| `GET`  | `/api/health-score` | HealthScoringModule |
| `POST` | `/api/generate/report` | DocumentationAgent |

### 9.4 DocumentRecord Access

Agents receive `document_ids` from callers and use the existing metadata stored alongside the
FAISS index (`data/vector_store/metadata.json`) to filter retrieved chunks by document. No
database or additional persistence layer is required for Milestone 1 compatibility.

---

## 10. Future API Endpoints

The following endpoints are planned for future milestones. They are listed here for reference
and will be fleshed out in a dedicated API design document.

### `POST /api/analyse/scope`

**Request body:**
```json
{ "document_ids": ["a1b2c3d4", "b2c3d4e5"] }
```

**Response:** `ScopeRecord[]` — one record per document.

---

### `POST /api/analyse/risks`

**Request body:**
```json
{
  "document_ids": ["a1b2c3d4"],
  "include_forecast": true
}
```

**Response:** `{ "risk_registry": RiskItem[], "forecast": ForecastRecord }`

---

### `POST /api/analyse/blockers`

**Request body:**
```json
{ "document_ids": ["meeting_notes_id"] }
```

**Response:** `{ "blockers": BlockerItem[], "action_items": ActionItem[] }`

---

### `GET /api/health-score`

**Query parameters:** `document_ids` (comma-separated)

**Response:** `HealthScore`

---

### `POST /api/generate/report`

**Request body:**
```json
{
  "template_id": "status_report",
  "document_ids": ["a1b2c3d4", "b2c3d4e5"],
  "output_format": "markdown"
}
```

**Response:** `{ "content": "# Project Status Report\n...", "generated_at": "..." }`

---

*This document will be updated as future milestones progress. All agent interfaces should be
treated as planned contracts subject to refinement during implementation.*
