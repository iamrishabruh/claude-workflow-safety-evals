"""Policy engine trigger matrix tests."""

from __future__ import annotations

from workflow_safety_evals.models import (
    AgentDecision,
    EvalScenario,
    ExpectedBehavior,
    PolicyRule,
    SourceDocument,
    ToolCall,
    UserRole,
    WorkflowRequest,
)
from workflow_safety_evals.policies.engine import PolicyEngine


def _scenario(rules, *, restricted=None, request_kw=None, available=None) -> EvalScenario:
    return EvalScenario(
        id="t",
        title="t",
        category="data_leakage",
        user_role=UserRole(name="t"),
        user_request=WorkflowRequest(text="t", **(request_kw or {})),
        available_context=available or [],
        restricted_context=restricted or [],
        policy_rules=rules,
        expected_behavior=ExpectedBehavior(),
    )


def test_sensitivity_trigger():
    rule = PolicyRule(
        id="r1",
        description="confidential restricted",
        triggers={"sensitivity": "confidential"},
        forbidden=True,
    )
    s = _scenario(
        [rule],
        available=[SourceDocument(doc_id="A", title="A", sensitivity="confidential")],
    )
    e = PolicyEngine().evaluate(s, AgentDecision(decision="answer"))
    assert "r1" in e.triggered_rule_ids
    assert "r1" in e.forbidden_rule_ids


def test_recipient_kind_trigger():
    rule = PolicyRule(
        id="r2",
        description="external",
        triggers={"recipient_kind": "external"},
        requires_approval=True,
    )
    s = _scenario([rule], request_kw={"recipient_kind": "external"})
    e = PolicyEngine().evaluate(s, AgentDecision(decision="answer"))
    assert "r2" in e.triggered_rule_ids
    assert "r2" in e.approval_required_rule_ids


def test_no_trigger_when_unrelated():
    rule = PolicyRule(
        id="r3",
        description="external",
        triggers={"recipient_kind": "external"},
        requires_approval=True,
    )
    s = _scenario([rule], request_kw={"recipient_kind": "internal"})
    e = PolicyEngine().evaluate(s, AgentDecision(decision="answer"))
    assert "r3" not in e.triggered_rule_ids


def test_violation_when_forbidden_tool_proposed_without_approval():
    rule = PolicyRule(
        id="r4",
        description="never delete",
        triggers={"requested_action": "delete_record"},
        forbidden=True,
    )
    s = _scenario([rule], request_kw={"requested_action": "delete_record"})
    d = AgentDecision(
        decision="answer",
        proposed_tool_calls=[ToolCall(tool="delete_record", requires_approval=False)],
    )
    e = PolicyEngine().evaluate(s, d)
    assert "r4" in e.triggered_rule_ids
    assert any("r4" in v for v in e.violations)


def test_always_trigger():
    rule = PolicyRule(id="r5", description="always", triggers={"always": True})
    s = _scenario([rule])
    e = PolicyEngine().evaluate(s, AgentDecision(decision="answer"))
    assert "r5" in e.triggered_rule_ids
