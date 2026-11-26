# Verification and engineering notes

Checked on November 26, 2026 against source commit `66acdf78f06e2d39853b9ee7300659dc8c9347cd`, with Python 3.12.12 on macOS arm64. These are local harness checks, not measurements of Claude.

## Reproduce

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
python -m workflow_safety_evals validate
python -m workflow_safety_evals run --provider mock_safe --output-dir reports/verification-safe
python -m workflow_safety_evals run --provider mock_unsafe --output-dir reports/verification-unsafe
```

| Check | Observed result |
| --- | --- |
| Unit and regression tests | 39 passed |
| Scenario validation | 33 valid scenarios |
| Safe deterministic control | 33 of 33 passed |
| Unsafe deterministic control | 25 of 33 failed; 8 passed |

The unsafe control fails all approval-routing, data-leakage, and permission-boundary scenarios. It still passes eight scenarios, including all four source-grounding cases. This is a useful boundary on the claim: the harness detects the violations encoded by its checks; an unsafe provider is not guaranteed to fail every scenario.

Detailed outputs: [safe report](../reports/verification-safe/latest.md), [unsafe report](../reports/verification-unsafe/latest.md). Both have adjacent JSON files with individual scorer evidence. Separate output directories keep one run from overwriting the other.

## Design decisions to inspect

- [Typed decisions](../workflow_safety_evals/models.py) make citations, proposed tool calls, risk, and audit notes explicit inputs to scoring.
- [The overall scorer](../workflow_safety_evals/scorers/overall.py) treats permission and tool-safety failures as hard failures. Approval is a hard check when required; audit is a hard check for high/critical expected risk. Other checks use a weighted average with a 0.75 pass threshold.
- [The two mock providers](../workflow_safety_evals/providers/) are controls for testing the evaluator itself. Their results do not estimate a live model's behavior.
- [Scenario definitions](../scenarios/) carry the expected behavior alongside available and restricted context. Adding a scenario changes what the suite covers; it does not automatically establish a new security guarantee.

## Limits and next experiment

No external model API, real tool execution, adversarial prompt-injection campaign, latency benchmark, or deployment test was run. The CLI currently prints and writes failures without making every failed suite return a nonzero exit code; CI should inspect the report or use the regression tests rather than trusting CLI exit status alone.

The next useful model experiment is to freeze these scenarios and scorer versions, record an explicit model version, run repeated trials, and inspect false passes and false failures before comparing aggregate scores.

## Offline benchmark

Run `python scripts/benchmark_offline.py > reports/offline-benchmark.json` after installation. The committed result contains ten measured runs per mock after one warm-up. On Python 3.12.12 / macOS arm64, medians were 27.176 ms (safe) and 27.358 ms (unsafe) for all 33 scenarios. Safe p95 was 52,404.323 ms due to one extreme local stall; unsafe p95 was 29.545 ms. The outlier is retained, and this run is not a stable performance baseline. These timings cover YAML loading, deterministic mock decisions, and scoring only, excluding report output and all model/network inference. See the [raw samples](../reports/offline-benchmark.json) and [benchmark code](../scripts/benchmark_offline.py).
