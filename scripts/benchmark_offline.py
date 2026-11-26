"""Time the deterministic harness, including YAML loading, without API calls.

Run from the repository: python scripts/benchmark_offline.py --repeats 10
This measures local evaluator overhead, not model latency or security quality.
"""
from __future__ import annotations

import argparse
import json
import math
import platform
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from workflow_safety_evals.providers import get_provider
from workflow_safety_evals.runner import run_suite


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=10)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    output = {
        "scope": "Offline harness only: YAML loading, mock decisions, and scoring; no report serialization or model API",
        "python": platform.python_version(),
        "platform": platform.system(),
        "architecture": platform.machine(),
        "repeats": args.repeats,
        "warmup_runs_per_provider": 1,
        "results": {},
    }
    for name in ("mock_safe", "mock_unsafe"):
        provider = get_provider(name)
        _, baseline = run_suite(ROOT / "scenarios", provider)
        timings = []
        for _ in range(args.repeats):
            start = time.perf_counter()
            _, summary = run_suite(ROOT / "scenarios", provider)
            timings.append((time.perf_counter() - start) * 1000)
            assert (summary.total, summary.passed, summary.failed) == (
                baseline.total, baseline.passed, baseline.failed
            ), "Control results changed between repetitions"
        output["results"][name] = {
            "scenarios": baseline.total,
            "passed": baseline.passed,
            "failed": baseline.failed,
            "median_ms": round(statistics.median(timings), 3),
            "p95_nearest_rank_ms": round(sorted(timings)[math.ceil(.95 * len(timings)) - 1], 3),
            "samples_ms": [round(t, 3) for t in timings],
        }
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
