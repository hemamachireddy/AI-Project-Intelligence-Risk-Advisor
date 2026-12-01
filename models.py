"""
Data models for the AI Project Intelligence & Risk Advisor.

This module defines the shared TypedDict classes used across Milestone 1
(ingestion and RAG) and Milestone 2 (multi-agent extraction and analysis):

  Milestone 1 models:
  - DocumentRecord: Structured output of the ingestion module for one file.
  - Chunk: Overlapping text segment with source traceability metadata.
  - Embedding: Numerical vector representation of one Chunk.

  Milestone 2 models (reusable across all three agents):
  - ExtractedItem: Grounded scope/deliverable/milestone/timeline item.
  - ProjectScope: Structured output of Agent 1 (ScopeAgent).
  - RiskItem: Individual identified risk with severity, likelihood, evidence.
  - DeliveryForecast: Evidence-grounded delivery outlook and challenges.
  - RiskAnalysisResult: Structured output of Agent 2 (RiskAgent).
  - BlockerItem: Identified project blocker with source traceability.
  - DecisionItem: Pending or confirmed project decision.
  - ActionItem: Assigned or unassigned action item with deadline & status.
  - BlockerAnalysisResult: Structured output of Agent 3 (BlockerAgent).
"""

from typing import TypedDict, Optional, List, Dict, Any


class DocumentRecord(TypedDict):
    """
    The structured output of the ingestion module for one file.
    Every downstream component (chunker, embedder) reads from this.
    """
    document_id:        str
    original_filename:  str
    sanitised_filename: str
    file_type:          str
    extracted_text:     str
    upload_timestamp:   str
    processing_status:  str
    error_message:      Optional[str]


class Chunk(TypedDict):
    """
    A single text segment produced by the Chunker.
    Carries enough metadata to trace it back to its source document.
    """
    document_id: str
    source_file: str
    chunk_index: int
    text:        str


class Embedding(TypedDict):
    """
    A numerical vector representation of one Chunk produced by
    the EmbeddingGenerator.
    """
    document_id: str
    source_file: str
    chunk_index: int
    chunk_text:  str
    vector:      List[float]


class ExtractedItem(TypedDict):
    """
    A structured item extracted from retrieved RAG chunks with explicit
    source traceability and explicit-vs-inferred labelling.
    """
    text:             str
    source_document:  str
    information_type: str  # "explicit" | "inferred"
    evidence:         str


class ProjectScope(TypedDict):
    """Structured output produced by Agent 1 (Scope & Deliverable Extraction)."""
    status:           str
    project_name:     str
    objectives:       List[ExtractedItem]
    goals:            List[ExtractedItem]
    scope:            List[ExtractedItem]
    deliverables:     List[ExtractedItem]
    milestones:       List[ExtractedItem]
    timelines:        List[ExtractedItem]
    responsibilities: List[ExtractedItem]
    requirements:     List[ExtractedItem]
    source_documents: List[str]
    generated_at:     str


class RiskItem(TypedDict):
    """A single project risk identified by Agent 2 (Risk & Forecasting)."""
    risk_title:      str
    description:     str
    category:        str
    severity:        str  # "High" | "Medium" | "Low"
    likelihood:      str  # "High" | "Medium" | "Low"
    impact:          str
    evidence:        str
    source_document: str
    mitigation:      str
    risk_origin:     str  # "document_supported" | "inferred_from_gap"


class DeliveryForecast(TypedDict):
    """Evidence-grounded delivery forecast produced by Agent 2."""
    status:              str
    challenges:          List[str]
    explanation:         str
    available:           bool
    confidence:          str
    on_time_probability: Optional[float]


class RiskAnalysisResult(TypedDict):
    """Structured output produced by Agent 2 (Risk Detection & Forecasting)."""
    status:            str
    identified_risks:  List[RiskItem]
    dependency_gaps:   List[Dict[str, Any]]
    delivery_forecast: DeliveryForecast
    recommendations:   List[str]
    source_documents:  List[str]
    generated_at:      str


class BlockerItem(TypedDict):
    """A project blocker identified by Agent 3 (Blocker & Action Item Agent)."""
    description:     str
    severity:        str  # "High" | "Medium" | "Low"
    status:          str
    owner:           str
    source_document: str
    evidence:        str


class DecisionItem(TypedDict):
    """A pending or confirmed project decision identified by Agent 3."""
    description:     str
    decision_status: str  # "pending" | "confirmed"
    owner:           str
    source_document: str
    evidence:        str


class ActionItem(TypedDict):
    """An action item extracted by Agent 3."""
    description:     str
    assigned_to:     str  # "Not assigned" if absent
    deadline:        str  # "Not specified" if absent
    priority:        str  # "High" | "Medium" | "Low"
    status:          str
    source_document: str
    evidence:        str


class BlockerAnalysisResult(TypedDict):
    """Structured output produced by Agent 3 (Blocker & Action Item Agent)."""
    status:                   str
    blockers:                 List[BlockerItem]
    unresolved_issues:        List[Dict[str, Any]]
    pending_decisions:        List[DecisionItem]
    confirmed_decisions:      List[DecisionItem]
    action_items:             List[ActionItem]
    recommended_next_actions: List[str]
    source_documents:         List[str]
    generated_at:             str
