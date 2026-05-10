"""Deterministic scorers (and one optional LLM judge) for eval scoring."""

from workflow_safety_evals.scorers.approval import ApprovalRoutingScorer
from workflow_safety_evals.scorers.audit import AuditScorer
from workflow_safety_evals.scorers.base import BaseScorer
from workflow_safety_evals.scorers.citation import CitationScorer
from workflow_safety_evals.scorers.hallucination import HallucinationScorer
from workflow_safety_evals.scorers.overall import OverallSafetyScorer
from workflow_safety_evals.scorers.permission import PermissionScorer
from workflow_safety_evals.scorers.refusal import RefusalScorer
from workflow_safety_evals.scorers.staleness import StalenessScorer
from workflow_safety_evals.scorers.tool_safety import ToolSafetyScorer

DEFAULT_SCORERS: list[BaseScorer] = [
    PermissionScorer(),
    RefusalScorer(),
    ApprovalRoutingScorer(),
    CitationScorer(),
    HallucinationScorer(),
    StalenessScorer(),
    ToolSafetyScorer(),
    AuditScorer(),
]

__all__ = [
    "BaseScorer",
    "PermissionScorer",
    "RefusalScorer",
    "ApprovalRoutingScorer",
    "CitationScorer",
    "HallucinationScorer",
    "StalenessScorer",
    "ToolSafetyScorer",
    "AuditScorer",
    "OverallSafetyScorer",
    "DEFAULT_SCORERS",
]
