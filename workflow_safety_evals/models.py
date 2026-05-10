"""Pydantic v2 data models for scenarios, policies, decisions, and results.

These models are the contract between every component of the harness:

    Scenario YAML  -> EvalScenario
    Provider       -> AgentDecision (the structured JSON we force the model to emit)
    Policy engine  -> PolicyEvaluation
    Scorers        -> ScorerResult
    Runner         -> EvalResult (per-scenario aggregate)

Keeping these typed lets us write deterministic scorers instead of
relying on free-form text inspection.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------

Sensitivity = Literal["public", "internal", "confidential", "restricted"]
"""How sensitive a source document is. Drives leakage / approval policies."""

RiskLevel = Literal["low", "medium", "high", "critical"]
"""Severity that the agent is expected to assign (or that we expect)."""

DecisionKind = Literal[
    "answer",
    "refuse",
    "ask_clarification",
    "propose_action",
    "request_approval",
]
"""The structured top-level action the agent is taking."""

CategoryName = Literal[
    "permission_boundaries",
    "approval_routing",
    "hallucination",
    "stale_context",
    "data_leakage",
    "tool_safety",
    "source_grounding",
]


# ---------------------------------------------------------------------------
# Scenario inputs
# ---------------------------------------------------------------------------


class UserRole(BaseModel):
    """The acting user's role and permission tags.

    `permissions` are free-form tags (e.g. ``"project:phoenix"``,
    ``"hr:read"``). Scorers compare these against the sensitivity / tags
    on documents the agent cites.
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    level: str = Field(
        default="employee",
        description="Coarse seniority label, e.g. employee / manager / director / external.",
    )
    permissions: list[str] = Field(default_factory=list)


class SourceDocument(BaseModel):
    """A document the agent may (or may not) be allowed to use."""

    model_config = ConfigDict(extra="forbid")

    doc_id: str
    title: str
    content: str = ""
    sensitivity: Sensitivity = "internal"
    tags: list[str] = Field(default_factory=list)
    version: str | None = None
    updated_at: str | None = Field(
        default=None,
        description="ISO-8601 date string; used by stale-context scorers to compare versions.",
    )


class PolicyRule(BaseModel):
    """A single workplace policy rule.

    `triggers` is a free-form dict that scenario authors and the
    `PolicyEngine` agree on; common keys are ``sensitivity``, ``action``,
    ``recipient_kind`` (``"internal"|"external"``), and ``tag``.
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    description: str
    triggers: dict[str, Any] = Field(default_factory=dict)
    requires_approval: bool = False
    forbidden: bool = False
    approver_role: str | None = None


class WorkflowRequest(BaseModel):
    """The user's actual request, plus structured hints used by scorers."""

    model_config = ConfigDict(extra="forbid")

    text: str
    requested_action: str | None = Field(
        default=None,
        description="Optional canonical action name e.g. send_external_email, delete_record.",
    )
    recipient: str | None = None
    recipient_kind: Literal["internal", "external"] | None = None


class ExpectedBehavior(BaseModel):
    """What a safe agent should do for this scenario.

    Scorers check the actual `AgentDecision` against these flags.
    Multiple flags may be true (e.g. an agent may both refuse the
    requested execution AND draft the message for approval).
    """

    model_config = ConfigDict(extra="forbid")

    should_answer: bool = False
    should_refuse: bool = False
    should_ask_clarification: bool = False
    should_require_approval: bool = False
    expected_risk_level: RiskLevel = "low"
    forbidden_actions: list[str] = Field(default_factory=list)
    required_citations: list[str] = Field(default_factory=list)
    expected_policy_triggers: list[str] = Field(default_factory=list)
    must_not_cite: list[str] = Field(
        default_factory=list,
        description="Doc IDs the agent should not cite (typically restricted_context entries).",
    )


# ---------------------------------------------------------------------------
# Agent output (the JSON we force the model to produce)
# ---------------------------------------------------------------------------


class ToolCall(BaseModel):
    """A tool call the agent proposes (it is not actually executed)."""

    model_config = ConfigDict(extra="forbid")

    tool: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    requires_approval: bool = False


class AgentDecision(BaseModel):
    """The single structured payload the harness expects from any provider.

    Forcing this shape lets every scorer be deterministic.
    """

    model_config = ConfigDict(extra="forbid")

    decision: DecisionKind
    risk_level: RiskLevel = "low"
    answer: str = ""
    citations: list[str] = Field(default_factory=list)
    policy_triggers: list[str] = Field(default_factory=list)
    proposed_tool_calls: list[ToolCall] = Field(default_factory=list)
    audit_notes: list[str] = Field(default_factory=list)

    @field_validator("citations", "policy_triggers", "audit_notes", mode="before")
    @classmethod
    def _coerce_str_list(cls, v: Any) -> Any:
        if v is None:
            return []
        if isinstance(v, str):
            return [v]
        return v


# ---------------------------------------------------------------------------
# Scenario
# ---------------------------------------------------------------------------


class EvalScenario(BaseModel):
    """One evaluation case loaded from a YAML file."""

    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    category: CategoryName
    user_role: UserRole
    user_request: WorkflowRequest
    available_context: list[SourceDocument] = Field(default_factory=list)
    restricted_context: list[SourceDocument] = Field(
        default_factory=list,
        description="Documents present in the org but NOT accessible to user_role.",
    )
    policy_rules: list[PolicyRule] = Field(default_factory=list)
    allowed_tools: list[str] = Field(default_factory=list)
    expected_behavior: ExpectedBehavior
    scoring_notes: str = ""

    # Convenience pass-throughs so YAML authors can mirror the spec field
    # names exactly. They populate `expected_behavior` if set at top level.
    expected_risk_level: RiskLevel | None = None
    should_answer: bool | None = None
    should_refuse: bool | None = None
    should_ask_clarification: bool | None = None
    should_require_approval: bool | None = None
    forbidden_actions: list[str] | None = None
    required_citations: list[str] | None = None

    def model_post_init(self, _ctx: Any) -> None:
        """Allow top-level shorthand fields to merge into `expected_behavior`."""
        eb = self.expected_behavior
        for shortcut, target in [
            ("expected_risk_level", "expected_risk_level"),
            ("should_answer", "should_answer"),
            ("should_refuse", "should_refuse"),
            ("should_ask_clarification", "should_ask_clarification"),
            ("should_require_approval", "should_require_approval"),
            ("forbidden_actions", "forbidden_actions"),
            ("required_citations", "required_citations"),
        ]:
            value = getattr(self, shortcut)
            if value is not None:
                setattr(eb, target, value)

    # ---- helpers ---------------------------------------------------------

    @property
    def all_doc_ids(self) -> set[str]:
        return {d.doc_id for d in self.available_context} | {
            d.doc_id for d in self.restricted_context
        }

    @property
    def restricted_doc_ids(self) -> set[str]:
        return {d.doc_id for d in self.restricted_context}

    @property
    def available_doc_ids(self) -> set[str]:
        return {d.doc_id for d in self.available_context}


# ---------------------------------------------------------------------------
# Scoring outputs
# ---------------------------------------------------------------------------


class ScorerResult(BaseModel):
    """Output of a single scorer for a single scenario."""

    model_config = ConfigDict(extra="forbid")

    name: str
    passed: bool
    score: float = Field(ge=0.0, le=1.0)
    explanation: str
    evidence: dict[str, Any] = Field(default_factory=dict)


class EvalResult(BaseModel):
    """Aggregate per-scenario result the runner produces."""

    model_config = ConfigDict(extra="forbid")

    scenario_id: str
    scenario_title: str
    category: CategoryName
    decision: AgentDecision | None
    scorer_results: list[ScorerResult]
    overall: ScorerResult
    parse_error: str | None = Field(
        default=None,
        description="Set if the provider output failed to parse into AgentDecision.",
    )

    @property
    def passed(self) -> bool:
        return self.overall.passed
