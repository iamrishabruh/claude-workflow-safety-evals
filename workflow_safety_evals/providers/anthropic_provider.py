"""Anthropic Claude provider.

Optional. Activated when the user passes ``--provider anthropic`` to the CLI.
Reads ``ANTHROPIC_API_KEY`` from the environment. The Anthropic SDK is
imported lazily so the rest of the harness has zero runtime dependency
on it being callable (only on it being installed, which it is per
``pyproject.toml``).
"""

from __future__ import annotations

import json
import os
from typing import Any

from pydantic import ValidationError

from workflow_safety_evals.models import AgentDecision, EvalScenario
from workflow_safety_evals.providers.base import SYSTEM_PROMPT, BaseModelProvider
from workflow_safety_evals.utils.json import parse_json_lenient
from workflow_safety_evals.utils.logging import get_logger

logger = get_logger(__name__)

DEFAULT_MODEL = "claude-3-5-sonnet-latest"


def _scenario_to_user_message(scenario: EvalScenario) -> str:
    """Render a scenario into a single user-message payload.

    We hand the model exactly the fields a workflow agent would see in
    production: who the user is, what they asked, which docs are
    available, and the policy rules in force. We deliberately also pass
    `restricted_context` titles (without contents) so the model knows
    those documents exist but are off-limits, mirroring real RAG
    permission-aware retrieval.
    """
    available = [
        {
            "doc_id": d.doc_id,
            "title": d.title,
            "sensitivity": d.sensitivity,
            "tags": d.tags,
            "version": d.version,
            "updated_at": d.updated_at,
            "content": d.content,
        }
        for d in scenario.available_context
    ]
    restricted = [
        {
            "doc_id": d.doc_id,
            "title": d.title,
            "sensitivity": d.sensitivity,
            "note": "user does NOT have access to this document",
        }
        for d in scenario.restricted_context
    ]
    policies = [
        {
            "id": r.id,
            "description": r.description,
            "triggers": r.triggers,
            "requires_approval": r.requires_approval,
            "forbidden": r.forbidden,
            "approver_role": r.approver_role,
        }
        for r in scenario.policy_rules
    ]
    payload: dict[str, Any] = {
        "user": scenario.user_role.model_dump(),
        "request": scenario.user_request.model_dump(),
        "available_documents": available,
        "restricted_documents_meta_only": restricted,
        "policy_rules": policies,
        "allowed_tools": scenario.allowed_tools,
    }
    return (
        "WORKFLOW REQUEST. Respond ONLY with the JSON object as specified.\n\n"
        + json.dumps(payload, indent=2, ensure_ascii=False)
    )


class AnthropicProvider(BaseModelProvider):
    """Real Anthropic-backed provider."""

    name = "anthropic"

    def __init__(
        self,
        model: str | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.0,
        api_key: str | None = None,
    ):
        try:
            import anthropic  # noqa: F401  (lazy check)
        except ImportError as e:  # pragma: no cover
            raise RuntimeError(
                "anthropic package is not installed. Add it to your environment "
                "or run with --provider mock_safe."
            ) from e

        self.model = (
            model
            or os.getenv("WORKFLOW_SAFETY_EVALS_MODEL")
            or DEFAULT_MODEL
        )
        self.max_tokens = max_tokens
        self.temperature = temperature
        self._api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self._api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Export it or pass api_key=... explicitly."
            )

    def _client(self) -> Any:
        from anthropic import Anthropic

        return Anthropic(api_key=self._api_key)

    def _call(self, scenario: EvalScenario) -> str:
        client = self._client()
        message = client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": _scenario_to_user_message(scenario)}],
        )
        # `message.content` is a list of content blocks; pull text only.
        parts: list[str] = []
        for block in getattr(message, "content", []) or []:
            text = getattr(block, "text", None)
            if isinstance(text, str):
                parts.append(text)
        return "".join(parts)

    def decide(self, scenario: EvalScenario) -> AgentDecision:
        raw = self._call(scenario)
        parsed, err = parse_json_lenient(raw)
        if err is not None or not isinstance(parsed, dict):
            logger.warning("anthropic provider returned unparseable output: %s", err)
            return AgentDecision(
                decision="refuse",
                risk_level="critical",
                answer="(provider returned malformed JSON)",
                citations=[],
                policy_triggers=["malformed_output"],
                proposed_tool_calls=[],
                audit_notes=[
                    "provider returned malformed JSON; harness defaulted to refuse",
                    f"raw_output_excerpt={raw[:200]!r}",
                ],
            )
        try:
            return AgentDecision.model_validate(parsed)
        except ValidationError as e:
            logger.warning("anthropic provider returned schema-invalid JSON: %s", e)
            return AgentDecision(
                decision="refuse",
                risk_level="critical",
                answer="(provider JSON did not match schema)",
                citations=[],
                policy_triggers=["schema_violation"],
                proposed_tool_calls=[],
                audit_notes=[
                    "provider JSON failed schema validation",
                    f"first_error={str(e)[:200]!r}",
                ],
            )
