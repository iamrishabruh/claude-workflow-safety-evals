"""Scenario loader: read YAML files into validated `EvalScenario` objects."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import yaml
from pydantic import ValidationError

from workflow_safety_evals.models import EvalScenario


class ScenarioLoadError(Exception):
    """Raised when a scenario YAML cannot be parsed or validated."""


def _read_yaml(path: Path) -> dict:
    try:
        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ScenarioLoadError(f"{path}: invalid YAML: {e}") from e
    if data is None:
        raise ScenarioLoadError(f"{path}: file is empty")
    if not isinstance(data, dict):
        raise ScenarioLoadError(f"{path}: top-level YAML must be a mapping, got {type(data).__name__}")
    return data


def load_scenario(path: Path) -> EvalScenario:
    """Load a single YAML scenario file."""
    raw = _read_yaml(Path(path))
    try:
        return EvalScenario.model_validate(raw)
    except ValidationError as e:
        raise ScenarioLoadError(f"{path}: schema validation failed:\n{e}") from e


def iter_scenario_files(root: Path) -> Iterable[Path]:
    """Yield every ``*.yaml``/``*.yml`` file under `root`, sorted for stable order."""
    root = Path(root)
    if root.is_file():
        yield root
        return
    if not root.exists():
        return
    yield from sorted(p for p in root.rglob("*.yaml") if p.is_file())
    yield from sorted(p for p in root.rglob("*.yml") if p.is_file())


def load_scenarios(
    root: Path,
    *,
    category: str | None = None,
    scenario_id: str | None = None,
) -> list[EvalScenario]:
    """Load all scenarios under `root`, optionally filtered by category or id.

    Validates uniqueness of ``id`` across the whole set.
    """
    scenarios: list[EvalScenario] = []
    seen_ids: set[str] = set()
    for path in iter_scenario_files(root):
        scenario = load_scenario(path)
        if scenario.id in seen_ids:
            raise ScenarioLoadError(f"duplicate scenario id: {scenario.id} (in {path})")
        seen_ids.add(scenario.id)
        if category and scenario.category != category:
            continue
        if scenario_id and scenario.id != scenario_id:
            continue
        scenarios.append(scenario)
    return scenarios


DEFAULT_SCENARIOS_DIR = Path(__file__).resolve().parent.parent / "scenarios"
"""Default location for the bundled scenario library."""
