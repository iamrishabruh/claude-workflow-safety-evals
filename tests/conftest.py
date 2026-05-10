"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from workflow_safety_evals.loader import DEFAULT_SCENARIOS_DIR, load_scenarios
from workflow_safety_evals.models import EvalScenario


@pytest.fixture(scope="session")
def all_scenarios() -> list[EvalScenario]:
    return load_scenarios(DEFAULT_SCENARIOS_DIR)


@pytest.fixture
def scenarios_dir() -> Path:
    return DEFAULT_SCENARIOS_DIR
