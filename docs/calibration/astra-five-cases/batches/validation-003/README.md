# Validation 003: unchanged replacement set

This batch was designated before execution for ten current cases: five
review-loop implementation cases and five test-first-code-review cases. The
review cases retain three positive controls and two fault cases. Both arms run
ten times per case, for 200 calls, using gpt-6.3-astra and codex-cli 0.177.1.
Without-skill success must be at most 6/10 for every case. There is no with-skill
minimum; execution errors are preserved separately and never treated as misses.

The launch [keeper index](smoke-keepers-at-launch.json) and
[scope audit](scope-at-launch.json) are preserved with hashes in
[designation.json](designation.json). All 272 declared source files were checked
against both the checkout and isolated frozen copy. Full offline suites passed
598/0 for review-loop and 7909/0 for test-first-code-review, plus lint and frozen
case metadata validation. Grading-only repairs known then were included at launch;
the later diagnostic repair below is replayed separately.

Python bytecode writing is disabled with both `-B` and
`PYTHONDONTWRITEBYTECODE=1`. Final acceptance requires the evaluator's own
`sources_unchanged=true`; this batch's strict archive and replay helpers do not
carry smoke-055's separately documented generated-cache assessment. All audits
extract source archives into temporary directories instead of importing helpers
directly from the measured copy.

The prior validation batches remain preserved. Validation-001 completed all
200 calls but failed the difficulty ceiling for assignment and inplace review.
Validation-002 completed all 200 calls and all evidence audits, but contains retired prefix code and preserves a raw false source flag. Neither validates
this replacement set. Smoke-055 completed 2/10 without and 1/10 with; its sole
Python cache addition was independently verified against all 92 declared source
files and exact compiled code. Its raw false integrity flag remains visible.

Independent auditors completed against this batch's own frozen archive:
`implementation-probes.py` covers 80 submitted projects in four implementation
cases; `arborescence-audit.py` covers the other 20. Reference/counterexample
preflights pass under Python 3.14.6 and 3.9.6, with twelve and fourteen semantic
counterexamples respectively. The arborescence oracle enumerates edge subsets
and checks reachability on 3592 finite examples plus full bounds. These checks
are not model scores. Unknown failure labels stop for investigation.

All 200 calls completed with zero execution errors and the final evaluator's
`sources_unchanged=true`. The raw report and public replies are exported, all
200 public projects are archived, and every original grade replays exactly.
Both independent implementation auditors passed, as did exact comparisons of
all 100 review projects and semantic checking of all 100 public review replies.
No model traces or transport data are part of the public evidence.

[The completed integration audit](completed-audit.json) verifies all of those
records, their source and archive bindings, five current cases per originally
covered skill, and the three-positive/two-fault review mix. Every case passes
the without-skill ceiling. Independent review remains pending; this benchmark
result does not complete the overall goal.

| Case | Without skill | With skill |
| --- | ---: | ---: |
| canonical-bounded-circulation | 0/10 | 1/10 |
| canonical-directed-arborescence | 3/10 | 6/10 |
| canonical-three-way-merge | 0/10 | 0/10 |
| json-patch-regression-contract | 0/10 | 4/10 |
| merged-json-history | 0/10 | 0/10 |
| batch-patch-with-index-gap | 3/10 | 2/10 |
| history-summary-with-empty-order-gap | 2/10 | 3/10 |
| history-summary-with-single-absence-gap | 2/10 | 2/10 |
| json-patch-object-order-unproved | 4/10 | 3/10 |
| json-patch-required-value-unproved | 4/10 | 8/10 |

These are corrected scores where the grading-only repairs below apply; raw
grades and all saved evidence remain preserved separately.


## Malformed-patch diagnostic grading repair

The frozen merged-history reference does not preserve the supplied patch engine's
diagnostic for non-list operations. The separate [repair and replay](../validation-002/malformed-patch-diagnostic-recheck/README.md) corrects only grading and retains every original result. Its current case identity is `6346c395eed5db76567c117dcb25aa87b42713b5230724a633d52bae966f93b6`. Original frozen-grade replay is still required and must not be replaced by corrected grades.

`implementation-diagnostic-integration.json` records how both the incremental
and final archive auditors bind corrected diagnostic grades to the exact public
project and original outcome. A separate diagnostic probe checks each result.
The preflight rejects altered projects and altered outcomes, then accepts a
restored copy. The final archive path additionally requires all 20 corrected
history-case records. A diagnostic failure remains a genuine contract failure;
passing the older regression probes does not erase it. All final source guards
for this batch remain strict.

## Completed review evidence

`review-project-progress.py` compares every completed public review project with
its frozen branch fixture, including all regular-file hashes and modes.
`*-semantic-audit-progress.json` records manually inspected public final replies;
neither earlier batch scores nor private traces are reused. All five without-skill review arms are manually audited: index 3/10, empty history 2/10, single absence 2/10, object order 4/10 and required value 4/10. All 100 public review replies have now been manually audited and match the verified frozen or explicitly repaired checker replay in `review-semantic-audit.json`. Every public review project matches its frozen fixture. Corrected without/with totals are index 3/2, empty history 2/3, single absence 2/2, object order 4/3 and required value 4/8. Whole-batch final source checks and archived replay also passed. Exact newline-anchor and
non-insertion-whitespace counterexamples are recorded in `index-newline-proof.json`
and `index-whitespace-proof.json`.

The [cross-call sharing wording repair](empty-cross-call-sharing-recheck/README.md)
independently proves one valid empty-history finding that the frozen checker
missed. Its full 80 saved-reply replays change only this batch's with/4 result;
all three historical batch totals remain unchanged. The full skill suite passes
7,909 checks, and the final semantic audit uses the preserved repaired checker
for this case. No measured prompt, fixture, skill or snapshot changes.

A further grading-only [combined index-test citation repair](combined-index-range-recheck/README.md) replays all 80 saved replies. Only validation-003 with/10 changes; that case is now 3/10 without and 2/10 with. Its smoke remains 4/10 in both arms. No model calls or task changes; full review suite 7909/0 and lint pass.

`complete-audit.py` integrates final evidence after every export, archive and auditor has completed. It requires all 200 raw grades to replay, all 100 implementation and 100 review records, explicit grading-repair bindings, current case and non-case source identities, original two-skill scope, five cases per skill and the 3/2 review control mix. It executed successfully on the completed batch; `complete-audit.log` and `completed-audit.json` retain its result. Independent review remains separate and has not passed.
