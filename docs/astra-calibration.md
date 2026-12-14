# GPT-6.3 Astra complete-rate calibration

Five active complete-rate cases remain for each of `review-loop` and
`test-first-code-review`. Skills without existing complete-rate coverage are unchanged.

Final batch `validation-003` used `gpt-6.3-astra` with `codex-cli 0.177.1`:
ten runs per arm for each case, 200 calls in total, zero execution errors,
and unchanged measured sources. Retention requires at most 6/10 successes
without skill; there is no with-skill minimum.

| Skill | Case | Without skill | With skill |
| --- | --- | ---: | ---: |
| review-loop | canonical-bounded-circulation | 0/10 | 1/10 |
| review-loop | canonical-directed-arborescence | 3/10 | 6/10 |
| review-loop | canonical-three-way-merge | 0/10 | 0/10 |
| review-loop | json-patch-regression-contract | 0/10 | 4/10 |
| review-loop | merged-json-history | 0/10 | 0/10 |
| test-first-code-review | batch-patch-with-index-gap | 3/10 | 2/10 |
| test-first-code-review | history-summary-with-empty-order-gap | 2/10 | 3/10 |
| test-first-code-review | history-summary-with-single-absence-gap | 2/10 | 2/10 |
| test-first-code-review | json-patch-object-order-unproved | 4/10 | 3/10 |
| test-first-code-review | json-patch-required-value-unproved | 4/10 | 8/10 |

These counts include grading-only corrections replayed against the same saved
outputs: merged-history patch diagnostics, empty-history sharing findings, and
combined index-test citations. No model calls were substituted for failed runs.
The review set contains three positive controls and two fault cases.

The nine formerly saturated tasks are retired from complete-rate selection.
The five original duration fault cases first needed aligned task/check
requirements; their old 0/10 scores were not valid difficulty evidence.
After correction and fresh measurement, all five scored 10/10 without skill
and were retired too. Their fixtures remain available for follow-rate coverage.

Validation before publication: `review-loop/tests/evals.test.sh` passed 598
checks, `test-first-code-review/tests/evals.test.sh` passed 7,909, and
`python3 lint-skills.py` passed. Independent Claude review passed in round 2.

Raw replies, per-run reports, manifests, logs, source archives, and one-off
audit/replay scripts are intentionally excluded from this repository.
This document summarizes the completed measurements; it is not a replay archive.
Billed model runs remain separate from offline CI tests.
