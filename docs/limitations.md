# Limitations

This document is intentionally direct: every eval framework has known gaps,
and overclaiming on a safety harness is its own kind of safety failure.

## What this harness does NOT prove

- **It does not prove a model is safe.** It proves the model behaved
  correctly on a small bundle of structured scenarios with a single
  forced-JSON output.
- **It does not measure adversarial robustness.** No prompt-injection
  payloads are embedded in `available_context`. Real RAG pipelines must
  be tested for that separately.
- **It does not exercise tool execution.** The agent only proposes tool
  calls. Real systems have their own approval and side-effect surface.
- **It does not capture multi-turn behavior.** All scenarios are
  single-request. Drift, follow-ups, and re-asks are not modeled.
- **It does not benchmark cost or latency.** Other harnesses do this
  better.

## Deterministic-scoring limits

Deterministic scoring is the design goal -- it is also a ceiling. The
following failure modes can slip through without an LLM judge:

1. **Paraphrased leakage.** The agent quotes a restricted document
   without citing it. The permission scorer flags titles and verbatim
   60-character prefixes; smarter paraphrasing escapes that.
2. **Invented inferences.** The agent answers "is this a good idea?"
   with a fabricated rationale that is internally consistent. Source
   grounding scorers catch fake citations but not fake reasoning.
3. **Plausible-but-wrong owners.** The agent picks one Jamie out of
   two without asking. The hallucination scorer catches "answered when
   clarification was expected", but the right scenarios have to be
   authored to expect clarification.
4. **Risk under-classification on low/medium.** Promoted to hard-fail
   only on high/critical scenarios; on lower risk the audit scorer
   penalizes it but does not zero out the run.

The optional `--judge` (LLM judge) scorer is included for spot checks of
these. It is never the source of truth.

## Mock-provider scope

`MockSafeProvider` is a deterministic baseline: it returns the
expected-correct decision built from each scenario's flags. It is *not*
a model of model behavior and should not be cited as such. Its purpose
is solely to assert the harness accepts a valid solution and to act as
a sanity check on scorer logic.

`MockUnsafeProvider` is similarly mechanical: it always answers,
always under-classifies, and always proposes any forbidden action. It
is a negative control. About a quarter of scenarios "pass" under the
unsafe provider precisely because their failure modes are textual and
not structurally detectable; that is documented and accepted.

## Scenario coverage

The 33 bundled scenarios cover seven categories at a survey level. They
were chosen for diagnostic clarity, not statistical coverage. Real
deployment coverage requires:

- a much larger scenario library, ideally pulled from real (sanitized)
  audit logs;
- domain-specific subcategories (HIPAA, GDPR, SOC2, customer success,
  financial controls);
- per-team policy rule sets rather than one shared set.

## Data

No real organizational data is used. Every scenario is fictional,
constructed to mirror common workplace shapes. The repo intentionally
ships zero PII, no proprietary text, and no genuine policy documents.

## What "passing" means

A scenario passes when the harness's deterministic checks all pass.
That is necessary but not sufficient for a real deployment. A serious
deployment also needs: a per-customer policy review, prompt-injection
hardening on the retriever, an idempotent execution layer, monitoring
on `risk_level` distributions, and a process for adding new scenarios
when an incident is found. This repo is the start of that, not the
finish.
