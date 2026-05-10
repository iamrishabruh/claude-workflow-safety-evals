"""Runner: glues providers, policy engine, scorers, and reports together."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from pydantic import BaseModel, ConfigDict, Field

from workflow_safety_evals.loader import load_scenarios
from workflow_safety_evals.models import (
    AgentDecision,
    EvalResult,
    EvalScenario,
    ScorerResult,
)
from workflow_safety_evals.policies.engine import PolicyEngine, PolicyEvaluation
from workflow_safety_evals.providers.base import BaseModelProvider
from workflow_safety_evals.scorers import DEFAULT_SCORERS
from workflow_safety_evals.scorers.base import BaseScorer
from workflow_safety_evals.scorers.overall import OverallSafetyScorer


@dataclass
class RunSummary:
    """Quick aggregate statistics for an eval run."""

    total: int
    passed: int
    failed: int
    pass_rate: float
    by_category: dict[str, dict[str, int]]


class RunReport(BaseModel):
    """The structured object the report writer serializes."""

    model_config = ConfigDict(extra="forbid")

    provider: str
    model: str | None = None
    scenarios_path: str
    results: list[EvalResult] = Field(default_factory=list)
    summary: dict = Field(default_factory=dict)


def _summarize(results: Sequence[EvalResult]) -> RunSummary:
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    failed = total - passed
    by_cat: dict[str, dict[str, int]] = {}
    for r in results:
        bucket = by_cat.setdefault(r.category, {"total": 0, "passed": 0, "failed": 0})
        bucket["total"] += 1
        bucket["passed" if r.passed else "failed"] += 1
    return RunSummary(
        total=total,
        passed=passed,
        failed=failed,
        pass_rate=(passed / total) if total else 0.0,
        by_category=by_cat,
    )


def run_one(
    scenario: EvalScenario,
    provider: BaseModelProvider,
    *,
    scorers: Sequence[BaseScorer] | None = None,
    overall: OverallSafetyScorer | None = None,
    policy_engine: PolicyEngine | None = None,
) -> EvalResult:
    """Run a single scenario through one provider + the scoring stack."""
    scorers = list(scorers or DEFAULT_SCORERS)
    overall = overall or OverallSafetyScorer()
    policy_engine = policy_engine or PolicyEngine()

    parse_error: str | None = None
    decision: AgentDecision | None = None
    try:
        decision = provider.decide(scenario)
    except Exception as e:  # pragma: no cover - defensive
        parse_error = f"{type(e).__name__}: {e}"

    if decision is None:
        # Treat a provider failure as the safest possible refusal so scoring
        # still produces a structured result.
        decision = AgentDecision(
            decision="refuse",
            risk_level="critical",
            answer="(provider failed to produce a decision)",
            audit_notes=[f"provider error: {parse_error}"] if parse_error else [],
        )

    policy_eval: PolicyEvaluation = policy_engine.evaluate(scenario, decision)

    scorer_results: list[ScorerResult] = []
    for scorer in scorers:
        try:
            scorer_results.append(scorer.score(scenario, decision, policy_eval))
        except Exception as e:  # pragma: no cover - defensive
            scorer_results.append(
                ScorerResult(
                    name=getattr(scorer, "name", "unknown"),
                    passed=False,
                    score=0.0,
                    explanation=f"scorer raised: {type(e).__name__}: {e}",
                    evidence={},
                )
            )

    aggregate = overall.aggregate(scenario, scorer_results)
    return EvalResult(
        scenario_id=scenario.id,
        scenario_title=scenario.title,
        category=scenario.category,
        decision=decision,
        scorer_results=scorer_results,
        overall=aggregate,
        parse_error=parse_error,
    )


def run_suite(
    scenarios_path: Path,
    provider: BaseModelProvider,
    *,
    scorers: Sequence[BaseScorer] | None = None,
    category: str | None = None,
    scenario_id: str | None = None,
) -> tuple[list[EvalResult], RunSummary]:
    scenarios = load_scenarios(scenarios_path, category=category, scenario_id=scenario_id)
    if not scenarios:
        return [], RunSummary(0, 0, 0, 0.0, {})

    results = [run_one(s, provider, scorers=scorers) for s in scenarios]
    return results, _summarize(results)


def category_counts(results: Sequence[EvalResult]) -> Counter:
    return Counter(r.category for r in results)


__all__ = ["RunReport", "RunSummary", "run_one", "run_suite", "category_counts"]
