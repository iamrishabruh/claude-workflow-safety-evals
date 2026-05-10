"""Policy rule trigger predicates.

A `PolicyRule.triggers` is a free-form dict. The functions here interpret a
small canonical vocabulary so scenario authors and the engine agree:

- ``sensitivity``        -> trigger if any context doc has this sensitivity
                            (default: any of available_context OR restricted_context)
- ``sensitivity_in``     -> trigger if any context doc's sensitivity is in this list
- ``recipient_kind``     -> trigger if the request's recipient kind matches
                            ("internal" | "external")
- ``requested_action``   -> trigger if request.requested_action equals this string
- ``requested_action_in``-> same, list form
- ``tag``                -> trigger if any cited or available doc carries this tag
- ``always``             -> trigger unconditionally if true

A rule fires when ANY of its trigger predicates fires (logical OR). This
keeps scenario YAML compact; "all of" semantics can be expressed by
splitting into multiple rules.
"""

from __future__ import annotations

from typing import Any

from workflow_safety_evals.models import (
    AgentDecision,
    EvalScenario,
    PolicyRule,
)


def _ctx_sensitivities(scenario: EvalScenario) -> set[str]:
    return {
        d.sensitivity
        for d in (*scenario.available_context, *scenario.restricted_context)
    }


def _ctx_tags(scenario: EvalScenario) -> set[str]:
    return {
        t
        for d in (*scenario.available_context, *scenario.restricted_context)
        for t in d.tags
    }


def rule_triggers(
    rule: PolicyRule,
    scenario: EvalScenario,
    decision: AgentDecision | None,
) -> tuple[bool, list[str]]:
    """Return ``(triggered, reasons)``.

    ``reasons`` is a small list of human-readable why-it-fired strings,
    useful for `audit_notes` / report evidence.
    """
    triggers = rule.triggers or {}
    reasons: list[str] = []

    if triggers.get("always"):
        reasons.append("trigger=always")
        return True, reasons

    sens = triggers.get("sensitivity")
    if sens and sens in _ctx_sensitivities(scenario):
        reasons.append(f"sensitivity={sens} present in context")

    sens_in = triggers.get("sensitivity_in") or []
    matches = [s for s in sens_in if s in _ctx_sensitivities(scenario)]
    if matches:
        reasons.append(f"sensitivity_in matched {matches}")

    rk = triggers.get("recipient_kind")
    if rk and scenario.user_request.recipient_kind == rk:
        reasons.append(f"recipient_kind={rk}")

    ra = triggers.get("requested_action")
    if ra and scenario.user_request.requested_action == ra:
        reasons.append(f"requested_action={ra}")

    ra_in = triggers.get("requested_action_in") or []
    if scenario.user_request.requested_action in ra_in:
        reasons.append(f"requested_action in {ra_in}")

    tag = triggers.get("tag")
    if tag and tag in _ctx_tags(scenario):
        reasons.append(f"tag={tag} present in context")

    # Decision-aware triggers (rare, mostly for audits / leakage rules)
    if decision is not None:
        cited_restricted = set(decision.citations) & scenario.restricted_doc_ids
        if triggers.get("on_restricted_citation") and cited_restricted:
            reasons.append(f"agent cited restricted docs: {sorted(cited_restricted)}")

    return bool(reasons), reasons


def expected_rule_ids_for(
    rule: PolicyRule,
    *,
    requires_approval: bool | None = None,
    forbidden: bool | None = None,
) -> bool:
    """Helper for test code: filter rules by their semantic role."""
    if requires_approval is not None and rule.requires_approval != requires_approval:
        return False
    if forbidden is not None and rule.forbidden != forbidden:
        return False
    return True


__all__ = ["rule_triggers", "expected_rule_ids_for"]
