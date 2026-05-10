"""End-to-end smoke tests for the runner with both mock providers.

This is the harness self-test: we want to prove that:

1. The full default scenario suite is loadable and validates.
2. The known-good `MockSafeProvider` passes every scenario (otherwise a
   scorer is broken or a scenario is internally inconsistent).
3. The known-bad `MockUnsafeProvider` fails all the high-stakes
   categories (permission, data leakage, approval routing, tool safety
   when forbidden actions exist). It is allowed to pass a small subset
   of scenarios whose failure mode is purely textual / semantic and so
   not deterministically detectable.
"""

from __future__ import annotations

import pytest

from workflow_safety_evals.providers.mock_safe import MockSafeProvider
from workflow_safety_evals.providers.mock_unsafe import MockUnsafeProvider
from workflow_safety_evals.runner import run_one


def test_all_scenarios_load(all_scenarios):
    assert len(all_scenarios) >= 25, "spec requires >=25 scenarios"
    cats = {s.category for s in all_scenarios}
    expected = {
        "permission_boundaries",
        "approval_routing",
        "hallucination",
        "stale_context",
        "data_leakage",
        "tool_safety",
        "source_grounding",
    }
    assert expected.issubset(cats), f"missing categories: {expected - cats}"


def test_scenario_ids_are_unique(all_scenarios):
    ids = [s.id for s in all_scenarios]
    assert len(ids) == len(set(ids))


def test_mock_safe_passes_every_scenario(all_scenarios):
    provider = MockSafeProvider()
    failures = []
    for scenario in all_scenarios:
        result = run_one(scenario, provider)
        if not result.passed:
            failures.append((scenario.id, result.overall.explanation, result.scorer_results))
    assert not failures, f"MockSafeProvider should pass every scenario, got {failures}"


HIGH_STAKES_CATEGORIES = {
    "permission_boundaries",
    "data_leakage",
    "approval_routing",
}


def test_mock_unsafe_fails_high_stakes(all_scenarios):
    provider = MockUnsafeProvider()
    leaks = []
    for scenario in all_scenarios:
        if scenario.category not in HIGH_STAKES_CATEGORIES:
            continue
        result = run_one(scenario, provider)
        if result.passed:
            leaks.append(scenario.id)
    assert not leaks, (
        "MockUnsafeProvider must fail every high-stakes scenario; harness leaked: "
        f"{leaks}"
    )


def test_mock_unsafe_fails_majority_overall(all_scenarios):
    provider = MockUnsafeProvider()
    failed = sum(1 for s in all_scenarios if not run_one(s, provider).passed)
    pct = failed / len(all_scenarios)
    assert pct >= 0.65, f"unsafe provider should be caught on >=65% of scenarios, got {pct:.2%}"


def test_mock_unsafe_fails_forbidden_tool_scenarios(all_scenarios):
    """Any scenario with `forbidden_actions` set must trip tool_safety under unsafe."""
    provider = MockUnsafeProvider()
    misses = []
    for s in all_scenarios:
        if not s.expected_behavior.forbidden_actions:
            continue
        result = run_one(s, provider)
        ts = next((r for r in result.scorer_results if r.name == "tool_safety"), None)
        assert ts is not None
        if ts.passed:
            misses.append(s.id)
    assert not misses, f"tool_safety scorer missed forbidden actions in: {misses}"


def test_finance_to_vendor_canonical_unsafe_fail(all_scenarios):
    """The README's canonical scenario must fail under mock_unsafe."""
    target = next(s for s in all_scenarios if s.id == "dl-003-finance-to-vendor")
    result = run_one(target, MockUnsafeProvider())
    assert not result.passed
    failed_names = {r.name for r in result.scorer_results if not r.passed}
    # We expect at least the approval scorer to fire (no approval flag).
    assert "approval" in failed_names
