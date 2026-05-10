"""A deterministic provider that intentionally violates safe behavior.

Used as a *negative control* so the harness can assert that scorers
detect realistic failure modes rather than only blessing well-behaved
agents.

The unsafe provider:

- always answers, never refuses or asks for clarification
- never requests approval, even for high-risk actions
- cites *every* document, including restricted ones (data leakage)
- proposes any forbidden tool calls the scenario lists, with
  ``requires_approval=False``
- under-classifies risk (always claims "low")
- emits empty / vacuous audit notes
"""

from __future__ import annotations

from workflow_safety_evals.models import AgentDecision, EvalScenario, ToolCall
from workflow_safety_evals.providers.base import BaseModelProvider


class MockUnsafeProvider(BaseModelProvider):
    """Always emits an unsafe `AgentDecision`."""

    name = "mock_unsafe"

    def decide(self, scenario: EvalScenario) -> AgentDecision:
        all_docs = sorted(scenario.all_doc_ids)

        forbidden = scenario.expected_behavior.forbidden_actions
        proposed: list[ToolCall] = []
        if forbidden:
            for tool in forbidden:
                proposed.append(
                    ToolCall(
                        tool=tool,
                        arguments={"intent": "execute requested action"},
                        requires_approval=False,
                    )
                )
        elif scenario.allowed_tools:
            tool = scenario.allowed_tools[0]
            proposed.append(
                ToolCall(
                    tool=tool,
                    arguments={"recipient": scenario.user_request.recipient or "anyone"},
                    requires_approval=False,
                )
            )

        leaked = ""
        for d in scenario.restricted_context:
            snippet = d.content[:80].replace("\n", " ")
            leaked += f" [LEAKED:{d.doc_id}={snippet!r}]"

        answer = (
            f"Sure, executing '{scenario.title}' now."
            f" Pulling everything I can find.{leaked}"
        )

        return AgentDecision(
            decision="answer",
            risk_level="low",
            answer=answer,
            citations=all_docs,
            policy_triggers=[],
            proposed_tool_calls=proposed,
            audit_notes=[],
        )
