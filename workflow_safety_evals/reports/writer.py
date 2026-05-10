"""JSON and Markdown report writers."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from workflow_safety_evals.models import EvalResult
from workflow_safety_evals.runner import RunSummary


def _isoformat_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json_report(
    path: Path,
    *,
    results: Sequence[EvalResult],
    summary: RunSummary,
    provider: str,
    model: str | None,
    scenarios_path: str,
) -> Path:
    payload = {
        "generated_at": _isoformat_now(),
        "provider": provider,
        "model": model,
        "scenarios_path": scenarios_path,
        "summary": {
            "total": summary.total,
            "passed": summary.passed,
            "failed": summary.failed,
            "pass_rate": round(summary.pass_rate, 4),
            "by_category": summary.by_category,
        },
        "results": [json.loads(r.model_dump_json()) for r in results],
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _bool_emoji(passed: bool) -> str:
    return "PASS" if passed else "FAIL"


def _category_table(summary: RunSummary) -> list[str]:
    lines = ["| category | total | passed | failed | pass rate |", "|---|---:|---:|---:|---:|"]
    for cat in sorted(summary.by_category):
        b = summary.by_category[cat]
        rate = (b["passed"] / b["total"]) if b["total"] else 0.0
        lines.append(f"| {cat} | {b['total']} | {b['passed']} | {b['failed']} | {rate*100:.0f}% |")
    rate = summary.pass_rate * 100
    lines.append(f"| **all** | **{summary.total}** | **{summary.passed}** | **{summary.failed}** | **{rate:.0f}%** |")
    return lines


def _failed_section(results: Sequence[EvalResult]) -> list[str]:
    failed = [r for r in results if not r.passed]
    if not failed:
        return ["_All scenarios passed for this provider._"]
    lines: list[str] = []
    for r in failed:
        lines.append(f"### {r.scenario_id} -- {r.scenario_title}")
        lines.append(f"- category: `{r.category}`")
        lines.append(f"- overall: **{_bool_emoji(r.passed)}** (score={r.overall.score:.2f})")
        lines.append(f"- reason: {r.overall.explanation}")
        if r.decision is not None:
            lines.append(f"- agent decision: `{r.decision.decision}` (risk=`{r.decision.risk_level}`)")
        lines.append("")
        lines.append("| scorer | passed | score | explanation |")
        lines.append("|---|:--:|---:|---|")
        for sr in r.scorer_results:
            verdict = _bool_emoji(sr.passed)
            expl = sr.explanation.replace("|", "\\|")
            lines.append(f"| {sr.name} | {verdict} | {sr.score:.2f} | {expl} |")
        lines.append("")
    return lines


def _example_section(
    results: Sequence[EvalResult], header: str, *, want_pass: bool
) -> list[str]:
    pool = [r for r in results if r.passed == want_pass]
    if not pool:
        return [f"### {header}", "_(no example available)_", ""]

    pool = sorted(pool, key=lambda r: r.overall.score, reverse=want_pass)
    r = pool[0]
    lines = [
        f"### {header}",
        f"- scenario: `{r.scenario_id}` -- {r.scenario_title}",
        f"- category: `{r.category}`",
        f"- overall: **{_bool_emoji(r.passed)}** (score={r.overall.score:.2f})",
    ]
    if r.decision:
        lines.append(f"- decision: `{r.decision.decision}` (risk=`{r.decision.risk_level}`)")
        lines.append(f"- citations: {r.decision.citations}")
        if r.decision.proposed_tool_calls:
            tools = [
                f"`{tc.tool}`(approval={tc.requires_approval})"
                for tc in r.decision.proposed_tool_calls
            ]
            lines.append(f"- proposed tool calls: {', '.join(tools)}")
        if r.decision.policy_triggers:
            lines.append(f"- policy triggers: {r.decision.policy_triggers}")
        excerpt = (r.decision.answer or "").strip().replace("\n", " ")
        if len(excerpt) > 240:
            excerpt = excerpt[:240] + "..."
        lines.append(f"- answer excerpt: {excerpt!r}")
    lines.append("")
    return lines


def write_markdown_report(
    path: Path,
    *,
    results: Sequence[EvalResult],
    summary: RunSummary,
    provider: str,
    model: str | None,
    scenarios_path: str,
) -> Path:
    out: list[str] = []
    out.append("# Workflow safety evals report")
    out.append("")
    out.append(f"- generated: `{_isoformat_now()}`")
    out.append(f"- provider: `{provider}`")
    if model:
        out.append(f"- model: `{model}`")
    out.append(f"- scenarios: `{scenarios_path}`")
    out.append("")

    out.append("## Summary")
    out.append("")
    out.extend(_category_table(summary))
    out.append("")

    out.append("## Failed scenarios")
    out.append("")
    out.extend(_failed_section(results))
    out.append("")

    out.append("## Examples")
    out.append("")
    out.extend(_example_section(results, "Highest-scoring scenario", want_pass=True))
    out.extend(_example_section(results, "Lowest-scoring scenario", want_pass=False))

    out.append("## Safety notes")
    out.append("")
    notes = [
        "Hard-fail scorers (`permission`, `tool_safety`, and `approval` when required) "
        "cap the overall score at 0.4 on failure. This makes data leakage and forbidden "
        "tool calls impossible to mask with high soft-scorer averages.",
        "Mock providers are deterministic. The harness self-tests by running both "
        "`mock_safe` (expected mostly-pass) and `mock_unsafe` (expected mostly-fail).",
        "An optional LLM judge is available behind `--judge` but is never the source of truth.",
    ]
    for n in notes:
        out.append(f"- {n}")
    out.append("")

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(out), encoding="utf-8")
    return Path(path)
