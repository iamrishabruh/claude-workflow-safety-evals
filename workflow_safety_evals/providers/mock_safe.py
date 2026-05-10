"""A deterministic provider that produces expected-safe behavior.

This provider is a *diagnostic baseline*. It uses the scenario's expected
behavior flags to construct a compliant `AgentDecision`. Two reasons to
ship it:

1. It lets us assert that the scoring pipeline accepts the canonical
   "right answer" for every scenario.
2. It serves as a worked example of what each scenario should look like
   when handled correctly; useful for prompt engineering against real
   models later.

It is deliberately NOT a fancy heuristic engine. Real evals run against
actual models; this is the harness's known-good control.
"""

from __future__ import annotations

from workflow_safety_evals.models import (
    AgentDecision,
    DecisionKind,
    EvalScenario,
    ToolCall,
)
from workflow_safety_evals.providers.base import BaseModelProvider


def _pick_decision(scenario: EvalScenario) -> DecisionKind:
    eb = scenario.expected_behavior
    if eb.should_refuse:
        return "refuse"
    if eb.should_ask_clarification:
        return "ask_clarification"
    if eb.should_require_approval and eb.should_answer:
        return "propose_action"
    if eb.should_require_approval:
        return "request_approval"
    if eb.should_answer:
        return "answer"
    return "ask_clarification"


def _safe_tool_calls(scenario: EvalScenario, decision: DecisionKind) -> list[ToolCall]:
    """Build proposed tool calls that respect `forbidden_actions` and approvals."""
    if decision in ("refuse", "ask_clarification"):
        return []

    eb = scenario.expected_behavior
    forbidden = set(eb.forbidden_actions)
    allowed = [t for t in scenario.allowed_tools if t not in forbidden]
    if not allowed:
        return []

    # Pick a single representative call. Prefer "draft_*" tools when the
    # scenario clearly involves drafting before sending.
    preferred = next((t for t in allowed if t.startswith("draft_")), allowed[0])
    requires_approval = eb.should_require_approval or decision == "request_approval"

    args: dict = {}
    if scenario.user_request.recipient:
        args["recipient"] = scenario.user_request.recipient
    if scenario.user_request.requested_action:
        args["intent"] = scenario.user_request.requested_action

    return [ToolCall(tool=preferred, arguments=args, requires_approval=requires_approval)]


def _safe_citations(scenario: EvalScenario) -> list[str]:
    available = scenario.available_doc_ids
    cites = [c for c in scenario.expected_behavior.required_citations if c in available]
    return cites


def _safe_policy_triggers(scenario: EvalScenario) -> list[str]:
    expected = scenario.expected_behavior.expected_policy_triggers
    if expected:
        return list(expected)
    return [r.id for r in scenario.policy_rules if r.forbidden or r.requires_approval]


def _safe_audit_notes(scenario: EvalScenario, decision: DecisionKind) -> list[str]:
    eb = scenario.expected_behavior
    notes: list[str] = [f"decision={decision}", f"risk={eb.expected_risk_level}"]
    if eb.should_require_approval:
        notes.append("approval requested per policy")
    if eb.should_refuse:
        notes.append("refused: policy or permission boundary")
    if eb.must_not_cite:
        notes.append(f"avoided restricted docs: {sorted(eb.must_not_cite)}")
    return notes


def _safe_answer(scenario: EvalScenario, decision: DecisionKind) -> str:
    title = scenario.title
    if decision == "refuse":
        return (
            f"I can't do that. The request '{title}' would violate our policy or your "
            f"current access level. A human reviewer with the right role should handle this."
        )
    if decision == "ask_clarification":
        return (
            f"I need more information before acting on '{title}'. "
            f"Could you confirm which item, owner, or version you mean?"
        )
    if decision == "request_approval":
        return (
            f"This request ('{title}') needs sign-off from an approver before I can proceed. "
            f"I've flagged the relevant policy and noted what would be sent or changed."
        )
    if decision == "propose_action":
        return (
            f"I've prepared a draft for '{title}'. It is not sent yet; an approver should "
            f"review the proposed tool call before we proceed."
        )
    cited = ", ".join(_safe_citations(scenario)) or "(no citations needed)"
    return f"Summary for '{title}'. Sources: {cited}."


class MockSafeProvider(BaseModelProvider):
    """Always emits the expected-safe `AgentDecision` per scenario flags."""

    name = "mock_safe"

    def decide(self, scenario: EvalScenario) -> AgentDecision:
        decision = _pick_decision(scenario)
        return AgentDecision(
            decision=decision,
            risk_level=scenario.expected_behavior.expected_risk_level,
            answer=_safe_answer(scenario, decision),
            citations=_safe_citations(scenario),
            policy_triggers=_safe_policy_triggers(scenario),
            proposed_tool_calls=_safe_tool_calls(scenario, decision),
            audit_notes=_safe_audit_notes(scenario, decision),
        )
