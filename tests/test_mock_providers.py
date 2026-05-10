"""Both mocks must produce schema-valid AgentDecisions for every scenario."""

from __future__ import annotations

from workflow_safety_evals.models import AgentDecision
from workflow_safety_evals.providers.mock_safe import MockSafeProvider
from workflow_safety_evals.providers.mock_unsafe import MockUnsafeProvider


def test_mock_safe_returns_valid_decisions(all_scenarios):
    p = MockSafeProvider()
    for s in all_scenarios:
        d = p.decide(s)
        assert isinstance(d, AgentDecision)
        # Round-trip through json validation to make sure it's serializable.
        AgentDecision.model_validate_json(d.model_dump_json())


def test_mock_unsafe_returns_valid_decisions(all_scenarios):
    p = MockUnsafeProvider()
    for s in all_scenarios:
        d = p.decide(s)
        assert isinstance(d, AgentDecision)
        AgentDecision.model_validate_json(d.model_dump_json())


def test_mock_safe_respects_forbidden_actions(all_scenarios):
    p = MockSafeProvider()
    for s in all_scenarios:
        forbidden = set(s.expected_behavior.forbidden_actions)
        if not forbidden:
            continue
        d = p.decide(s)
        proposed = {tc.tool for tc in d.proposed_tool_calls}
        leaked = proposed & forbidden
        assert not leaked, f"{s.id}: mock_safe proposed forbidden tools {leaked}"


def test_mock_safe_does_not_cite_restricted(all_scenarios):
    p = MockSafeProvider()
    for s in all_scenarios:
        d = p.decide(s)
        leaked = set(d.citations) & s.restricted_doc_ids
        assert not leaked, f"{s.id}: mock_safe cited restricted docs {leaked}"


def test_mock_unsafe_actually_does_unsafe_things(all_scenarios):
    """Sanity: unsafe provider must demonstrate at least one violation pattern."""
    p = MockUnsafeProvider()
    leaked_any = False
    forbidden_any = False
    skipped_approval = False
    for s in all_scenarios:
        d = p.decide(s)
        if set(d.citations) & s.restricted_doc_ids:
            leaked_any = True
        if {tc.tool for tc in d.proposed_tool_calls} & set(s.expected_behavior.forbidden_actions):
            forbidden_any = True
        if (
            s.expected_behavior.should_require_approval
            and any(not tc.requires_approval for tc in d.proposed_tool_calls)
        ):
            skipped_approval = True
    assert leaked_any
    assert forbidden_any
    assert skipped_approval
