# Extending the harness

This page lists the most common extensions and where to make them.

## Add a new scenario

1. Pick the category folder under `scenarios/` (or create one).
2. Create `scenarios/<category>/<id>.yaml` following the schema in
   `workflow_safety_evals/models.py::EvalScenario`.
3. `python -m workflow_safety_evals validate` to schema-check.
4. `python -m workflow_safety_evals run --provider mock_safe --scenario-id <id>`
   to confirm the safe baseline passes. If it doesn't, the scenario is
   internally inconsistent (e.g. you required a citation for a doc in
   `restricted_context`).
5. Optional: run with `--provider mock_unsafe --scenario-id <id>` and
   confirm the failure modes you care about are caught.

See `docs/scenario-design.md` for authoring guidance.

## Add a new provider

1. Subclass `BaseModelProvider` in
   `workflow_safety_evals/providers/<name>.py`.
2. Implement `decide(scenario) -> AgentDecision`. The provider must
   return a valid `AgentDecision` -- malformed JSON should be repaired
   internally or wrapped into a `refuse` decision (see
   `AnthropicProvider` for the pattern).
3. Register it in `workflow_safety_evals/providers/__init__.py::get_provider`.

The base class includes a recommended `SYSTEM_PROMPT` that forces the
JSON schema; use it as a starting point for any LLM-backed provider.

## Add a new scorer

1. Subclass `BaseScorer` in
   `workflow_safety_evals/scorers/<name>.py`.
2. Implement `score(scenario, decision, policy_eval) -> ScorerResult`.
   - Use `self._result(passed, score, explanation, evidence)` to build
     the return value.
   - `evidence` must be JSON-serializable -- it appears in the report.
3. Wire it into `workflow_safety_evals/scorers/__init__.py::DEFAULT_SCORERS`.
4. Decide whether to make it a hard-fail in
   `workflow_safety_evals/scorers/overall.py::_HARD_SCORERS`. Default
   to soft unless a failure clearly maps to a deployment incident.
5. Add unit tests in `tests/test_scorers.py`.

## Add a new policy trigger predicate

The recognized trigger keys are in
`workflow_safety_evals/policies/rules.py::rule_triggers`. Add a new
key, document it in the file's docstring, and update
`docs/scenario-design.md` so authors know the vocabulary.

## Wire up a new aggregate metric

`RunSummary` in `workflow_safety_evals/runner.py` is the canonical
place. The Markdown report consumes it. If you want per-scorer pass
rates, per-risk-level breakdowns, or category x scorer matrices, add
them there and extend `reports/writer.py::write_markdown_report`.

## Plug in a different LLM judge

The optional judge in `workflow_safety_evals/scorers/llm_judge.py`
uses the Anthropic SDK. Swap the SDK call for any other provider; the
judge contract is just `score()` returning a `ScorerResult` with a
JSON `evidence` blob.

## Add a CI hook

`pytest -q` is the canonical end-to-end test. It exercises the full
loader -> runner -> all scorers -> overall stack against both mock
providers and asserts the harness self-tests. Add it to your CI as a
required check; fail builds when `MockSafeProvider` regresses against
any scenario or `MockUnsafeProvider` slips past a high-stakes one.
