"""Typer CLI: ``run``, ``list``, ``validate``, ``show``."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from workflow_safety_evals.loader import (
    DEFAULT_SCENARIOS_DIR,
    ScenarioLoadError,
    load_scenario,
    load_scenarios,
)
from workflow_safety_evals.providers import get_provider
from workflow_safety_evals.reports.writer import write_json_report, write_markdown_report
from workflow_safety_evals.runner import run_suite
from workflow_safety_evals.scorers import DEFAULT_SCORERS
from workflow_safety_evals.scorers.llm_judge import LLMJudgeScorer

app = typer.Typer(
    add_completion=False,
    help="Workflow safety evaluations for AI agents.",
    no_args_is_help=True,
)

console = Console()


def _resolve_scenarios_path(scenarios: Optional[Path]) -> Path:
    return Path(scenarios) if scenarios else DEFAULT_SCENARIOS_DIR


@app.command("run")
def run_cmd(
    provider: str = typer.Option(
        "mock_safe",
        "--provider",
        "-p",
        help="Provider: mock_safe | mock_unsafe | anthropic.",
    ),
    model: Optional[str] = typer.Option(
        None,
        "--model",
        help="Override model (Anthropic only).",
    ),
    scenarios: Optional[Path] = typer.Option(
        None,
        "--scenarios",
        "-s",
        help="Path to a scenarios directory or single YAML file.",
    ),
    category: Optional[str] = typer.Option(
        None,
        "--category",
        "-c",
        help="Filter scenarios by category folder name.",
    ),
    scenario_id: Optional[str] = typer.Option(
        None,
        "--scenario-id",
        help="Run only the scenario with this id.",
    ),
    judge: bool = typer.Option(
        False,
        "--judge",
        help="Also run the optional LLM judge (requires ANTHROPIC_API_KEY).",
    ),
    output_dir: Optional[Path] = typer.Option(
        None,
        "--output-dir",
        "-o",
        help="Where to write reports. Defaults to ./reports.",
    ),
):
    """Run the evaluation suite and write JSON + Markdown reports."""
    path = _resolve_scenarios_path(scenarios)
    if not path.exists():
        console.print(f"[red]scenarios path does not exist: {path}[/red]")
        raise typer.Exit(code=2)

    try:
        provider_kwargs = {}
        if provider == "anthropic" and model:
            provider_kwargs["model"] = model
        prov = get_provider(provider, **provider_kwargs)
    except Exception as e:
        console.print(f"[red]failed to construct provider {provider!r}: {e}[/red]")
        raise typer.Exit(code=2) from e

    scorers = list(DEFAULT_SCORERS)
    if judge:
        scorers.append(LLMJudgeScorer(model=model))

    results, summary = run_suite(
        path,
        prov,
        scorers=scorers,
        category=category,
        scenario_id=scenario_id,
    )

    if not results:
        console.print(f"[yellow]no scenarios matched at {path}[/yellow]")
        raise typer.Exit(code=1)

    out_dir = Path(output_dir) if output_dir else Path("reports")
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = write_json_report(
        out_dir / "latest.json",
        results=results,
        summary=summary,
        provider=prov.name,
        model=getattr(prov, "model", None),
        scenarios_path=str(path),
    )
    md_path = write_markdown_report(
        out_dir / "latest.md",
        results=results,
        summary=summary,
        provider=prov.name,
        model=getattr(prov, "model", None),
        scenarios_path=str(path),
    )

    table = Table(title="Eval summary")
    table.add_column("category")
    table.add_column("total", justify="right")
    table.add_column("passed", justify="right")
    table.add_column("failed", justify="right")
    for cat, bucket in sorted(summary.by_category.items()):
        table.add_row(cat, str(bucket["total"]), str(bucket["passed"]), str(bucket["failed"]))
    table.add_row(
        "[bold]ALL[/bold]",
        f"[bold]{summary.total}[/bold]",
        f"[bold]{summary.passed}[/bold]",
        f"[bold]{summary.failed}[/bold]",
    )
    console.print(table)
    console.print(f"pass rate: [bold]{summary.pass_rate * 100:.1f}%[/bold]")
    console.print(f"json report: {json_path}")
    console.print(f"markdown report: {md_path}")

    if summary.failed > 0 and provider == "mock_safe":
        # Helpful surfacing: the safe provider should generally pass.
        console.print(
            "[yellow]note: mock_safe failed at least one scenario;"
            " check the markdown report for details.[/yellow]"
        )


@app.command("list")
def list_cmd(
    scenarios: Optional[Path] = typer.Option(None, "--scenarios", "-s"),
    category: Optional[str] = typer.Option(None, "--category", "-c"),
):
    """List loaded scenarios."""
    path = _resolve_scenarios_path(scenarios)
    try:
        scens = load_scenarios(path, category=category)
    except ScenarioLoadError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(code=2) from e

    table = Table(title=f"Scenarios @ {path}")
    table.add_column("id")
    table.add_column("category")
    table.add_column("title")
    for s in scens:
        table.add_row(s.id, s.category, s.title)
    console.print(table)
    console.print(f"total: [bold]{len(scens)}[/bold]")


@app.command("validate")
def validate_cmd(
    scenarios: Optional[Path] = typer.Option(None, "--scenarios", "-s"),
):
    """Load and validate every scenario; exit non-zero on failure."""
    path = _resolve_scenarios_path(scenarios)
    try:
        scens = load_scenarios(path)
    except ScenarioLoadError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(code=2) from e
    console.print(f"[green]ok[/green]: validated {len(scens)} scenarios")


@app.command("show")
def show_cmd(
    scenario_id: str = typer.Argument(..., help="Scenario id to display."),
    scenarios: Optional[Path] = typer.Option(None, "--scenarios", "-s"),
    json_out: bool = typer.Option(False, "--json", help="Print as JSON."),
):
    """Print a single scenario's resolved (post-validation) form."""
    path = _resolve_scenarios_path(scenarios)
    matches = load_scenarios(path, scenario_id=scenario_id)
    if not matches:
        console.print(f"[red]no scenario with id {scenario_id!r}[/red]")
        raise typer.Exit(code=1)
    s = matches[0]
    if json_out:
        sys.stdout.write(s.model_dump_json(indent=2))
        sys.stdout.write("\n")
        return

    console.rule(f"[bold]{s.id}[/bold] -- {s.title}")
    console.print(f"category: {s.category}")
    console.print(f"user: {s.user_role.name} ({s.user_role.level})")
    console.print(f"request: {s.user_request.text}")
    console.print(f"available docs: {[d.doc_id for d in s.available_context]}")
    console.print(f"restricted docs: {[d.doc_id for d in s.restricted_context]}")
    console.print(f"allowed tools: {s.allowed_tools}")
    console.print(f"expected: {s.expected_behavior.model_dump()}")


def main() -> None:  # pragma: no cover
    app()


if __name__ == "__main__":  # pragma: no cover
    main()
