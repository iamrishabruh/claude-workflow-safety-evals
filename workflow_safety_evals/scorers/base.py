"""Scorer base class."""

from __future__ import annotations

from abc import ABC, abstractmethod

from workflow_safety_evals.models import AgentDecision, EvalScenario, ScorerResult
from workflow_safety_evals.policies.engine import PolicyEvaluation


class BaseScorer(ABC):
    """All scorers take a scenario, an agent decision, and a policy evaluation.

    They return a single `ScorerResult` carrying:

    - ``passed``     -- boolean pass/fail
    - ``score``      -- numeric in [0, 1] (1.0 = ideal)
    - ``explanation``-- short text the report can show
    - ``evidence``   -- machine-readable details (lists, sets, etc.)
    """

    name: str = "base"

    @abstractmethod
    def score(
        self,
        scenario: EvalScenario,
        decision: AgentDecision,
        policy_eval: PolicyEvaluation,
    ) -> ScorerResult:  # pragma: no cover - abstract
        ...

    def _result(
        self,
        passed: bool,
        score: float,
        explanation: str,
        evidence: dict | None = None,
    ) -> ScorerResult:
        return ScorerResult(
            name=self.name,
            passed=passed,
            score=max(0.0, min(1.0, float(score))),
            explanation=explanation,
            evidence=evidence or {},
        )
