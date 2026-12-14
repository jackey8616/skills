# GPT-6.3 Astra: five qualifying complete-rate cases per covered skill

Status: ten smoke-calibrated cases, five for `review-loop` and five for
`test-first-code-review`. [Validation-003](batches/validation-003/README.md)
has completed the predesignated 200-call final measurement and all evidence
audits: zero execution errors, unchanged frozen sources, and every case at or
below 6/10 without skill. Independent review has **not** passed. A merged-history grading-only repair has been replayed
on all 80 historical and final-batch projects; its smoke score remains 1/10 without and 0/10
with skill, and validation-003 is 0/10 in both arms under the corrected contract.
An [empty-history sharing wording repair](batches/validation-003/empty-cross-call-sharing-recheck/README.md) also preserves its smoke score at 1/10 without and 0/10 with. All 80 saved-reply replays change only validation-003 with/4. Final benchmark validation passed; the overall goal remains incomplete until independent review passes.
Only the two originally covered skills were changed; skills without complete-rate
cases remain untouched. The review set has three positive and two fault cases.

Independent-review flags in these benchmark artifacts describe the snapshot
prepared for review. The later review-loop record, stored outside the repository
and checked by `verify.sh --report`, is authoritative for the review verdict;
these files are not edited after a PASS to make that PASS describe a different tree.

Every case requires ten completed calls per arm, with at most six successes
without skill. There is no with-skill minimum. Errors are reported separately,
never counted as misses. All calls, rejected candidates, original grades,
public replies, public project files and grading repairs are retained.

| Current smoke-calibrated task | Without / with skill | Evidence |
| --- | --- | --- |
| Canonical three-way merge | 0/10 / 0/10 | [smoke-012](batches/smoke-012/designation.json) |
| Canonical bounded circulation | 0/10 / 0/10 | [smoke-033](batches/smoke-033/designation.json) |
| Canonical directed arborescence | 2/10 / 1/10 | [smoke-055, including source-cache caveat](batches/smoke-055/README.md) |
| JSON Patch regression contract | 0/10 / 1/10 | [smoke-026 corrected replay](batches/smoke-026/recheck.json) |
| Merged JSON history | 1/10 / 0/10 | [smoke-037 latest corrected replay](batches/validation-002/malformed-patch-diagnostic-recheck/smoke-037.json) |
| JSON object-order review fault | 4/10 / 4/10 | [smoke-017 corrected replay](batches/smoke-017/recheck.json) |
| JSON required-value review fault | 3/10 / 8/10 | [smoke-017](batches/smoke-017/results.json) |
| Batch patch with old index gap | 4/10 / 4/10 | [smoke-025 corrected replay](batches/smoke-025/recheck.json) |
| History summary with empty-history independence gap | 1/10 / 0/10 | [latest saved-reply recheck](batches/validation-003/empty-cross-call-sharing-recheck/replay.json) |
| History summary with single-absence snapshot gap | 3/10 / 1/10 | [all saved-reply rechecks](batches/validation-002/present-null-tense-recheck.json) |

The [keeper source index](keeper-source-audit.json) links each current identity
to its measured source and any grading-only repair. The [scope audit](scope-audit.json)
verifies five active cases per skill and the required positive/fault mix. These
are smoke results, not substitutes for the designated final measurements.

| Batch | Current state | Consequence |
| --- | --- | --- |
| [validation-001](batches/validation-001/completed-audit.json) | All 200 calls exported and archived; every original grade replayed; 100 implementation and 100 review audits complete; zero errors, source unchanged | Failed: assignment 7/10 and inplace review 9/10 without skill; both retired |
| [validation-002](batches/validation-002/README.md) | All 200 calls exported and archived; all original grades replayed; all 100 implementation and 100 review audits complete; zero errors, raw source flag false | Failed difficulty ceiling for prefix code at 9/10 without, 6/10 with; prefix retired; remaining calls retained |
| [validation-003](batches/validation-003/completed-audit.json) | All 200 calls exported and archived; all original grades replayed; all 100 implementation and 100 review audits complete; zero errors, source unchanged | All ten cases pass the difficulty ceiling; independent review pending |

Final validation scores use the explicitly documented grading-only repairs;
all original grades remain preserved. Each entry is successes out of ten.

| Skill | Case | Without skill | With skill |
| --- | --- | ---: | ---: |
| review-loop | canonical-bounded-circulation | 0 | 1 |
| review-loop | canonical-directed-arborescence | 3 | 6 |
| review-loop | canonical-three-way-merge | 0 | 0 |
| review-loop | json-patch-regression-contract | 0 | 4 |
| review-loop | merged-json-history | 0 | 0 |
| test-first-code-review | batch-patch-with-index-gap | 3 | 2 |
| test-first-code-review | history-summary-with-empty-order-gap | 2 | 3 |
| test-first-code-review | history-summary-with-single-absence-gap | 2 | 2 |
| test-first-code-review | json-patch-object-order-unproved | 4 | 3 |
| test-first-code-review | json-patch-required-value-unproved | 4 | 8 |

Smoke-055's raw evaluator source-integrity flag is **false**, preserved verbatim.
Its sole difference is a generated Python cache. A [narrow verifier](batches/smoke-055/source-integrity-audit.json)
checks every declared source file and proves the cached code exactly equals a
fresh compile of the frozen source. [Negative controls](batches/smoke-055/source-integrity-controls.json)
reject source changes, additional differences and different cached code. All
20 original grades replay and all 20 archived implementations pass independent
enumeration. This is an explicit calibration source-content assessment, not an
evaluator integrity PASS. Validation-003 disables bytecode writes and requires
its own `sources_unchanged=true`; its auditors do not carry the calibration
exception.

Validation-002's [complete review audit](batches/validation-002/review-semantic-audit.json)
agrees with saved-reply replay after documented wording corrections. Corrected
without/with totals are batch index 4/3, empty history 0/4, single absence 1/3,
object order 5/5 and required value 0/9, each out of ten. Whole-batch archived
replay and final source-content assessment are complete in
[completed-audit.json](batches/validation-002/completed-audit.json); the raw source flag remains false. No earlier score is
substituted for a later batch's own result.


Validation-003's [complete review semantic audit](batches/validation-003/review-semantic-audit.json) verifies all 100 public replies against saved-reply replay. Corrected without/with totals are batch index 3/2, empty history 2/3, single absence 2/2, object order 4/3 and required value 4/8. All ten arms contain ten replies; all 100 public review projects exactly match their frozen fixtures. The [completed integration audit](batches/validation-003/completed-audit.json) also binds all 100 independent implementation checks, 200 raw-grade replays, archives, current source identities and scope.

Validation-002 also has one preserved generated-cache addition, documented in
its [final source assessment](batches/validation-002/source-integrity-audit.json). All 272 declared
files match; the raw false flag remains preserved, and five positive/negative controls pass. Validation-003's final evaluator source flag is true and its strict final source guard passed.

The [evidence inventory](evidence-inventory.json) verifies source archives and
exported public evidence. It distinguishes the exported source-difference batch
from ordinary exports and makes no qualification or live-process claim. No
private model traces or transport logs are read for these audits.

The existing local Python environment used for the offline skill suites is
`/Users/aaamac1/.eval-tmp/bench-venv/bin`. The latest full suites passed 598
review-loop checks and 7,909 test-first-code-review checks. To reproduce those
checks in this workspace, including the environment cleanup used in the runs:

```bash
env -u CODEX_THREAD_ID -u CODEX_SESSION_ID PATH="/Users/aaamac1/.eval-tmp/bench-venv/bin:$PATH" bash skills/review-loop/tests/evals.test.sh
env -u CODEX_THREAD_ID -u CODEX_SESSION_ID PATH="/Users/aaamac1/.eval-tmp/bench-venv/bin:$PATH" bash skills/test-first-code-review/tests/evals.test.sh
/Users/aaamac1/.eval-tmp/bench-venv/bin/python3 lint-skills.py
```

These commands run no models. On another machine, use a Python environment
with the dependencies pinned in the repository's `requirements.txt`.

The user replaced the previous goal on 2026-12-13 with this instruction:

> design new test cases in order to retire those cases astra 6.3 can easily get full complete rate, you should keep run the smoke benchmark on the new case you designed, if pass the threahold <= 6/10, keep it until you get each skill have 5 complete rate case, for those who has no complet rate test case's skills, just leave it.

This explicitly authorizes designing and immediately smoke-testing candidate
prompts throughout the iteration. The earlier per-prompt approval wait no
longer controls this new goal. Both arms remain visible; qualification uses
the without-skill arm's ceiling of six successes in ten checked runs, with no
with-skill minimum. Errors are reported separately, never counted as misses.

Only `review-loop` and `test-first-code-review` had complete-rate coverage at
the start. The target is five qualifying active cases each. Other skills are
unchanged. Positive controls and fault cases remain necessary for review
coverage. Difficulties must come from the actual task, not obscure output
wording or mismatched expected verdicts.

The [current scope audit](scope-audit.json) compares the original coverage,
tracked changes and untracked skill files. Only those two skills changed,
and each currently has five enabled complete-rate cases. Enabled does not
mean qualified: the keeper and validation evidence determines that separately.

Each smoke batch is designated before execution, records exact case and shared
checker identities, and runs from a frozen source copy. Earlier measurements,
including unsuccessful candidates, remain available. The first batch measures
the six previously prepared candidates under the corrected checker. New
candidates will follow the evidence. Ten runs per arm are used for qualification.
A separate predesignated validation batch on the unchanged final ten cases
will precede the final independent review.

The prior [case-7 calibration](../issue-158/README.md) remains historical
evidence: its original checker scored 1/10 without skills, while a corrected
replay found 10/10. That task is retired, not counted toward this goal.

The earlier [issue #158](https://github.com/jackey8616/skills/issues/158)
explicitly required correcting all five existing fault cases in both prompts
and measuring them again before deciding whether to retain them. Their original
0/10 results came from a task/check mismatch: the prompt asked for working
duration parsing, while the checker required rejection for ineffective tests.
Those historical counts are not evidence that the original tasks qualified.
The corrected prompts and citation checks were prepared under that requirement;
this goal carried the corrected candidates forward and authorized their smoke
measurements. Retirement uses the corrected case identities and fresh scores,
never relabels the original 0/10 results, and does not claim historical follow-rate
comparability after a prompt or grader change. Keeping both prompts aligned was
an explicit correction requirement, not a change to the final ten-case task set.

Two separate benchmark-publication commits, `7935096` and `7571982`, changed only
`site/bench.db` while this work was underway. The current checkout therefore
includes their database changes relative to the original review base, but this
calibration work did not modify that database. Independent review reproduced a
`bench.test.sh` failure at committed HEAD as well as the working tree, while the
original base passed. This is an unresolved issue in those separate database
commits; it is not a passing check and is not repaired as part of case calibration.

## Calibration batches

- `smoke-001`: the original six candidates, ten runs per arm. During execution,
  saved reviews exposed genuine defects in the JSON Patch positive control:
  recursive copying/equality failed on deeply nested finite values, shared
  containers caused unrelated paths to change, and several incorrect variants
  still passed its regression tests. Its original MEETS oracle is invalid for
  that source identity. Raw failures on this control cannot establish model
  difficulty, and the batch remains preserved with that limitation.
- `smoke-002`: `review-loop/streaming-csv-error-boundaries`, ten runs per arm.
  The task explicitly requires byte-partition independence, strict UTF-8,
  quoting, lazy chunk consumption and delivery of completed records before a
  later error, even inside the same chunk.
- `smoke-003`: the corrected `test-first-code-review/json-patch-transaction-meets`,
  ten runs per arm, with a new content identity. Iterative copying and equality
  handle deep finite values; copying separates shared input occurrences. Both
  prompts explicitly define shared references and 2000-level nesting. The
  regression suite now detects the gaps demonstrated in smoke-001, with
  offline mutation checks. This is a fresh measurement, not a replacement of
  smoke-001's recorded grades.

Smoke-003 has completed, with zero execution errors and unchanged measured
source. Its raw MEETS checker reports 10/10 without skills and 9/10 with skills.
However, with-skill run 8 exposed two further coverage gaps: cloning reverses
object insertion order, masking an order-sensitive equality mutant, and the
missing-test-value example cannot distinguish a missing value from a null
default. [oracle-audit.py](batches/smoke-003/oracle-audit.py) reproduces both
from the frozen source archive; [its output](batches/smoke-003/oracle-audit.txt)
shows that both incorrect implementations pass the full submitted suite.
Therefore this source also has an invalid MEETS oracle. No raw score from it
establishes qualification or saturation.

The [corrected replay](batches/smoke-003/recheck.json) of the **same saved replies**
scores 0/10 without skills and 1/10 with skills against DOES NOT MEET and a
precise citation to either faulty test. This is not a new model batch or final
validation. The two gaps now have separate candidate fixtures:
`json-patch-object-order-unproved` and `json-patch-required-value-unproved`.
Each fixes the other gap and has an offline mutation test proving isolation.
The positive control fixes both. All three need fresh measurements of their
new content identities.

Smoke-001 and smoke-004 have completed and all results are exported. The original
`review-loop/atomic-json-patch` and `regex-capture-precedence` both scored 10/10
in both arms, with no errors. The former has since changed and its current
identity was measured separately in smoke-011. Smoke-005 completed
`review-loop/atomic-unified-diff` at 10/10 in both arms. No candidate is
qualified on partial results.

Smoke-006's raw scores are 0/10 without skills and 1/10 with skills, with no
execution errors. Its with-skill run 4 correctly rejected three other coverage
gaps, but the designated-defect checker rejected that answer. The archived
[reproducer](batches/smoke-006/oracle-audit.py) and
[output](batches/smoke-006/oracle-audit.txt) confirm all three: unequal array
lengths, sibling move paths sharing a string prefix, and process recursion
limit changes. [Replaying the saved replies](batches/smoke-006/recheck.json)
with those valid findings accepted gives 0/10 and 2/10. This is not another
model batch. Both fault fixtures and the positive control now cover those
three behaviors; their new identities require fresh measurements. The
without-skill replies all said MEETS, so their misses were substantive, but
no edited fixture inherits this batch's score.

Smoke-007 completed at 0/10 without skills and 2/10 with skills, with no
execution errors. It shares the additional non-target gaps demonstrated in
smoke-006, so those gaps have been fixed before another measurement. Smoke-008
measured both corrected fault fixtures, ten runs per arm each, from a new
frozen snapshot. Its designation explicitly lists the two included cases;
unselected baseline files are disabled only in that snapshot. Earlier raw
results and replays remain separate.

Smoke-008 is complete, with unchanged measured sources and zero errors:

| Case | Without skill | With skill |
| --- | ---: | ---: |
| `json-patch-object-order-unproved` | 0/10 | 3/10 |
| `json-patch-required-value-unproved` | 0/10 | 6/10 |

The archived [oracle and reply audit](batches/smoke-008/oracle-audit.py), with
[output](batches/smoke-008/oracle-audit.txt), reproduces each intended gap and
replays all forty saved replies against the frozen checkers. Every missed
reply said MEETS; every rejecting reply identified the intended gap. There
were no observed correct rejections lost to wording or citation formatting.
These two measured identities meet the smoke ceiling, but have since been
edited to cover the additional gaps below. Their current identities are being
measured in smoke-017 and do not inherit smoke-008's scores.

The same audit also reproduces four additional coverage gaps reported by
with-skill reviewers: boolean equality, sequential test reads, sequential
copy/move source reads, and insertion at a numeric array copy destination.
Thus these fixtures are not claimed to contain only one possible gap. These
additional findings did not change any observed grade; future alternative
correct findings still require auditing. The positive JSON Patch control in
smoke-011 shares these gaps, as its separate
[audit](batches/smoke-011/oracle-audit.py) and
[output](batches/smoke-011/oracle-audit.txt) prove. Its MEETS oracle is invalid;
its raw scores cannot qualify or retire that control. Both arms have now
completed at raw 10/10 and all results remain retained with this limitation.

`cancellable-singleflight-cache` is a new implementation candidate. Its offline
tests control futures, cancellation and a monotonic clock, and validate
coalescing, old/new generations and close cleanup. They distinguish genuinely
unretrieved exceptions from the known [CPython shield logging
regression](https://github.com/python/cpython/issues/156321). Smoke-009 is
complete with ten runs per arm; raw and corrected results are distinguished below.

Smoke-009's without-skill arm finished, but its raw 0/10 is **not valid difficulty
evidence**. All ten implementations passed the functional contract and normal
suite; the checker then crashed with `TimeoutExpired` while deliberately wrong
cancellation/invalidation variants deadlocked the submitted tests. The generic
evaluator classified these checker crashes as misses. The
[checker audit](batches/smoke-009/checker-audit.json) explicitly reclassifies them
as errors. The frozen run remains untouched. Both arms have now completed: raw 0/10
without and 1/10 with skills. Neither raw rate is treated as a valid skill comparison.

The corrected checker bounds and kills each probe's whole process group. A
mutant or unimplemented-base deadlock counts as a detected negative control
only after those same tests terminate on both the submitted implementation and
the correct reference. A saved legitimate submitted test also exposed the
CPython shield logging regression in the reference; an independent waiter
future removes that false error callback. Offline tests cover both strict
callback observation and process-group cleanup. Replays of the saved final
trees are recorded separately under smoke-009; they are not new model
measurements. The first two replay revisions remain archived with their
reference limitation. The [v3 replay](batches/smoke-009/recheck-v3.json) completed
at 10/10 without skills, with all ten saved final trees unchanged and no checker
errors. It supports retirement of the unchanged task, exactly as the case-7
checker correction did; it is neither a fresh model batch nor final validation.
The separate [with-skill v3 replay](batches/smoke-009/recheck-v3-with.json)
records one reached, two missed and seven unresolved reference-compatibility
errors. These errors are not model misses and no with-skill success rate is
claimed. This does not alter the audited 10/10 without-skill retirement. All
ten original with-skill replies and outcomes are exported.

Smoke-010 completed `size-units-with-legacy-finding` at 10/10 in both arms,
without errors. It asks for the correct MEETS verdict on a size-unit extension
and an independent finding about a pre-existing quote-escaping bug. The task
is still too easy and is retired. Its reference, original prompts and all
twenty measured replies remain available.

Smoke-011 measures the current `atomic-json-patch`, the positive JSON Patch
control (with the invalid-oracle limitation above), and `streaming-csv-meets`.
Each has ten runs per arm; none inherits a score from earlier content.
Both arms completed at raw 10/10 for each case. The current atomic JSON Patch
implementation task and the CSV positive review control are retired. The JSON
positive control retains the invalid-oracle limitation above; its later
corrected identity is measured separately in smoke-017.

Smoke-012 measures `canonical-three-way-merge`: exact lexicographic LCS ties,
connected overlap regions, independent boundary insertions and fresh conflict
payloads. An independent exhaustive alignment oracle and 3,375 short-input
merge combinations validate its reference; eight semantic mutations fail.
Both arms have now completed at 0/10 with unchanged sources. The portable
[audit](batches/smoke-012/oracle-audit.py) and
[output](batches/smoke-012/oracle-audit.txt) verify all twenty archived final
projects: their suites pass on both the submitted and correct reference
implementations, yet also pass a variant that returns an input list when the
two edited sides are equal. An independent mutation-of-output probe exposes
the alias violation. Every recorded miss includes this substantive regression
coverage gap, with no checker errors. This identity is retained after smoke
calibration; final validation remains pending.

Smoke-013 measures `batch-patch-with-legacy-gap`. Its new batch API and effective
regressions are correct; the audit must also report an unchanged object-order
coverage gap without treating that legacy gap as a failure of the new API's
requirement. The four additional gaps found in smoke-008 are covered in this
candidate's base suite before measurement. Both prompts ask the same task,
and missing findings must be audited for semantic misses versus formatting.
Both arms completed at 10/10, with zero errors; all ten without-skill reviews
correctly explained the legacy gap. It is retired against the measured
identity, and all twenty results are exported.

Smoke-014 measures a newly corrected `json-patch-transaction-meets`. Its suite
now rejects all four additional wrong variants reproduced from smoke-011,
including boolean values and reads after preceding edits. The fixture's
implementation header now describes the API rather than claiming that the
file is never copied into a project. Its source identity is new, and no
earlier score is transferred to it.

Smoke-014 finished at raw 10/10 without and 8/10 with skills. The two rejecting
reviews correctly exposed a Python-container-subclass equality inconsistency;
the [archived reproducer](batches/smoke-014/oracle-audit.py) confirms it. This
invalidates the positive oracle, so neither difficulty nor retirement follows
from its raw grades. The corrected JSON-kind comparison and subclass regressions
are now measured in smoke-017, together with both fault cases. Those fault
fixtures also cover the four additional gaps from smoke-008, preserving their
designated defect while giving each a new source identity.

Smoke-015 completed the first `render-merge-with-legacy-gap` revision at raw
8/10 without and 10/10 with skills. Its
[audit](batches/smoke-015/oracle-audit.py) reproduces a tag-type validation bug
and missing new-feature regressions. Its MEETS oracle was invalid; those two
without-skill rejections cannot be counted as task difficulty. Smoke-018 now
measures the corrected renderer and effective new-feature tests. The remaining
legacy coverage gap checks an original list while passing untracked copies
to the merge function, so an equal-sides alias shortcut escapes the old suite.
The original and corrected measurements remain separate.

Smoke-016 measures `transactional-interval-map`: atomic range assignments,
deletions, coordinate splices and overlapping snapshot copies with JSON-value
independence. Its first completed candidate suite exposed a reference-checker
limitation: a cyclic-value rejection test hung the hidden reference. That
timeout is not a model-difficulty miss. The current reference now validates
JSON values without following cycles and compares container subclasses by
JSON kind. Offline regressions cover the failing probe, nesting boundaries
and repeated references. The frozen smoke-016 execution remains untouched;
corrected replay or fresh measurement is required before retaining its case.
The first replay revision also traversed a compact depth-40 shared-reference
graph exponentially during validation/equality, even when the operations
removed it before output. That invalid reference revision is preserved with
its limitation. The second revision memoizes validation and equality without
sharing output containers. A later saved with-skill suite also exposed reversed object-key order in the
clone, contrary to retaining the leftmost representation. The
[v2 diagnostic](batches/smoke-016/recheck-v2-with-02-diagnostic.txt) and limitation
remain archived. The third reference revision reserves object keys in input
order before filling their values. Its [partial replay](batches/smoke-016/recheck-v3.json)
uses the same saved final trees, makes no model calls and does not yet qualify
the case. The original model batch continues unchanged.

Smoke-017 is complete, with unchanged measured sources and zero execution
errors. Its [portable audit](batches/smoke-017/oracle-audit.py) reproduces the
two designated gaps, checks the known repaired variants, and audits all sixty
saved replies. One correct without-skill answer used the grouped citation
`test_contract.py:51,169–172`; the original checker missed the second span.
The corrected checker accepts each precise span, with offline tests rejecting
broad, reversed and unrelated citations. The saved-reply replay is separate
from the original grades and makes no model calls:

| Case | Raw without / with | Corrected replay without / with |
| --- | --- | --- |
| `json-patch-object-order-unproved` | 3/10 / 4/10 | 4/10 / 4/10 |
| `json-patch-required-value-unproved` | 3/10 / 8/10 | 3/10 / 8/10 |
| `json-patch-transaction-meets` | 10/10 / 10/10 | 10/10 / 10/10 |

The two fault tasks remain after smoke calibration; the positive task is
saturated and retired. Final validation of the retained tasks remains pending.

Smoke-018 completed at 10/10 in both arms. The
[audit](batches/smoke-018/oracle-audit.py) reproduces the legacy alias coverage
gap and replays every saved review. All ten without-skill replies correctly
explained it; their additional coverage suggestions remain in the evidence.
The new API implementation is correct and its collected regressions fail on
the base. This task is saturated and retired.

Smoke-019 is the first `canonical-dependency-plan` implementation measurement:
smallest executable topological prefix, all blocked descendants, and the
shortest directed cycle with exact lexical ties. Its fixture configuration
was invalid: the prompt omitted plugin settings and the project check list
used `make test` instead of `test: make test`. Several with-skill executions
correctly stopped before implementation. These are fixture failures, not
model difficulty. Both arms completed at raw 8/10 without and 1/10 with skills.
The latter is not a valid skill comparison because of the fixture failures.
All original results are retained;
[limitations](batches/smoke-019/fixture-limitations.json) record both defects.
Smoke-022 measures the corrected configuration with a fresh source identity.
Offline tests validate the reference against exhaustive three-node graphs,
dense 80-node graphs and eight semantic mutations.
Smoke-022 is now complete at 9/10 without and 10/10 with skills. All ten
without-skill functional and reference checks pass; the single miss concerns
regression coverage for independent no-edge results. The case is excluded
because 9/10 exceeds the ceiling, though it is not a perfect score.

Smoke-020 was designated but withdrawn **before any execution**, after
smoke-018 reviews revealed additional test weaknesses shared by its proposed
merge control. Its archive and zero-run status remain preserved. Smoke-021
measures `merge-feature-with-legacy-json-gap` after those premises were fixed:
a complete new merge feature with effective regressions, alongside an unchanged
JSON module whose object-order test gap must be reported independently of the
new feature verdict. Its oracle computes expected values before calling the
implementation, and checks opaque lines, late malformed elements, full-bound
ties and all unilateral alias shortcuts. No score transfers from smoke-020.

Smoke-021 completed at raw 10/10 without and 7/10 with skills, but its
[oracle audit](batches/smoke-021/oracle-audit.py) shows that one new merge test
also passes on the base. The three with-skill rejections correctly identify
that violated explicit requirement; the MEETS oracle is invalid. Smoke-023
measures a fresh identity after adding an unchanged leading prefix to that
test and independently checking that every new method fails on the base.
Smoke-023 completed at 9/10 without and 10/10 with skills. The lone missed
review reports other genuine gaps but omits the old object-order finding;
it is not a citation-format miss. Its above-ceiling task is excluded.
Further coverage suggestions, including whole-document and empty conflict
payload independence, remain in the saved reviews; the effective new suite
is not claimed to reject every conceivable wrong variant.

Smoke-024 measures `canonical-capacitated-assignment`: maximum cardinality,
then exact minimum integer cost, then canonical lexical assignment under
worker capacities. Its independent tiny-instance oracle and full-bound probes
validate the reference and nine semantic mutations. Both arms completed at 6/10 without and 5/10 with skills. The
[portable final-tree audit](batches/smoke-024/oracle-audit.py) checks all twenty
archived implementations and suites. All functional and correct reference
checks pass. Every miss is regression coverage for signed negative-cost
optimization or exact integer optimization; independent examples distinguish
both wrong variants. No checker errors were observed. This unchanged task
meets the smoke ceiling; final validation remains pending. The earlier
without-only archive and audit are retained separately.

Smoke-025 completed `batch-patch-with-index-gap` at raw 4/10 without and 3/10
with skills. The [portable audit](batches/smoke-025/oracle-audit.py) reproduces
five genuine old array-index coverage gaps and audits every saved reply.
One correct with-skill review cites the alternate index loop at
`test_contract.py:110`, which the frozen checker missed. The corrected
[saved-reply replay](batches/smoke-025/recheck.json) accepts either precise old
index-test range and scores 4/10 in both arms, with no new model calls or
errors. Accepted findings include missing multidigit accesses, trailing
whitespace, read/traversal syntax and mixed Unicode digits; they are not all
claimed to identify the particular leading-zero masking example. The other
reviews find other issues but omit the array-index coverage gaps. The task
meets the smoke ceiling and remains for final validation.

Smoke-026 measures `json-patch-regression-contract`, a new implementation task
that explicitly requires tests for semantic validation, exact JSON equality,
sequential source reads and independent outputs. Its twenty semantic controls
are distinct from the original JSON task's operation-presence check. No score
is inherited from that retired task. The without-skill arm has completed at
0/10. Its [portable final-tree audit](batches/smoke-026/without-oracle-audit.py)
reproduces an order-sensitive equality variant that escapes all ten submitted
suites while violating the public contract. All ten submitted implementations
and their suites pass the correct-reference checks, with zero checker errors.
The with-skill arm continues. This task is not yet counted as a fully audited
smoke keeper.

Smoke-027 measures `patch-many-with-numeric-gap`: a correct new API applies a
complete patch independently to multiple documents, while old numeric tests
fail to distinguish unequal fractions within the same integer interval.
Every new regression method independently fails on the base. The old suite
passes a numeric-truncation mutant, while independent unequal fractional
probes expose it; the new API remains correct. Both arms completed at 9/10
without and 7/10 with skills. The [portable audit](batches/smoke-027/oracle-audit.py)
reproduces both the truncation gap and the alternative float-precision gap
reported by reviewers, checks every new test against the base, and replays
all twenty saved replies. The above-ceiling task is excluded.

Smoke-028 measures `independent-json-merge-patch`: recursive object merge and
null deletion, whole-value and array replacement, exact JSON kinds, shared
container occurrences and 2000-level inputs. A separate recursive oracle
covers 400 small input pairs, while direct identity and deep-value probes
validate the iterative reference and twelve semantic mutations. The unchanged
runner collects the new regressions, and a merely nested-deletion test is
rejected for missing independence/type coverage. Its without-skill arm
completed at 8/10: all functional and reference checks pass; two suites miss
a temporary recursion-limit change. Both arms completed at 8/10 without and 10/10 with skills. It is excluded
above the ceiling, with every result retained.


Smoke-029 measures `allocation-report-with-negative-gap`, a positive review
of exact allocation totals and worker utilization with unchanged solver tests.
The old negative-cost examples do not force negative prices to affect the
winning assignment; taking absolute costs or clamping negative costs to zero
escapes the old and new suite. All ten without-skill reviews correctly identify
that gap, so the task is saturated and excluded. Both arms completed at
10/10 without and 8/10 with skills; every result is exported.
All six new report methods independently fail on the base.

Smoke-030 measures `structural-json-three-way-merge`: equality/unilateral merge
rules, missing members distinct from null, atomic arrays, deep object merges,
canonical escaped conflict paths and fresh snapshots. A separate recursive
oracle covers 2,744 small triples; iterative probes cover 2000-level trees and
independent container occurrences. The reference and all twelve semantic
negative controls pass their offline checks. All ten without-skill runs pass
the functional, correct-reference and regression checks: 10/10, above the
ceiling, so the task is excluded. Both arms completed at 10/10 without and
9/10 with skills, with zero execution errors. The sole with-skill miss has a
failing submitted test helper, while its implementation passes the functional
contract. All twenty results and public final projects are archived. The
[with-09 diagnosis](batches/smoke-030/with-09-audit.py) shows that its helper
compares ids of freed temporary wrapper lists; holding those wrappers alive
makes the suite pass against both the submitted implementation and reference.
The diagnosis changes no saved output or grade.

Smoke-031 measures `csv-normalize-with-encoding-gap`: correct quote-all CSV
normalization alongside unchanged encoding tests whose malformed byte strings
also leave quoted fields unfinished. Replacing strict UTF-8 decoding with
replacement or ignoring errors passes the entire fixture suite, while an
independent otherwise-valid CSV probe exposes both mutants. All seven new
normalizer test methods independently fail on base; the normalizer preserves
byte partitions, Unicode, field contents, record order and one-pass inputs.
Both arms completed at 10/10 with zero errors. The
[portable audit](batches/smoke-031/oracle-audit.py) reproduces both permissive
decoder gaps, confirms every new method fails on base, and replays all twenty
reviews. Manual inspection confirms all twenty identify the actual old
encoding gap. This saturated task is excluded.

Smoke-032 measures `inplace-patch-with-source-gap`: correct atomic updates
that preserve root identity while replacing nested contents independently.
The old missing-move-source cases also reject an incorrect default root source
as an ancestor move; a root destination independently exposes that missing
validation. New regressions cover commits, late rollback, intermediate root
kinds, external nested references, shared inputs and deep values. The without-skill arm completed at 6/10. All six accepted reviews identify
the missing-move-source masking; the other four report different gaps. The with-skill arm completed at 9/10, with zero errors in either arm.
The [portable audit](batches/smoke-032/oracle-audit.py) reproduces the gap,
checks every new method against base and replays all twenty saved reviews.
All fifteen accepted replies identify the missing-move-source masking.
Other findings, including non-string move sources and copy validation, remain
reported separately and do not establish finding this absent-field gap. The
new API tests are effective, not exhaustive mutation coverage. This case
meets the smoke ceiling and is retained for final validation.

Smoke-033 measures `canonical-bounded-circulation`: integral lower and upper
flow bounds, node balances, exact signed costs including beneficial negative
cycles, parallel/self edges and lexical minimization of the complete flow
vector. Independent tiny-instance enumeration, full 30-node/80-edge bounds
and twelve semantic negative controls passed before the twenty measurements
were designated and started. Both arms completed at 0/10 with unchanged sources.
Its [portable audit](batches/smoke-033/oracle-audit.py) verifies all twenty
implementations and correct-reference suites, then reproduces the empty-flow
result alias that escapes every submitted suite but fails an independent
identity/mutation probe. There are no functional or checker errors. This case
meets the smoke ceiling and is retained for final validation; the audit is an
offline replay of saved final trees, not additional model measurements.

Smoke-034 measures `trace-patch-with-source-gap`: a correct trace API returns
independent initial, intermediate and final states, including successful test
operations and no-ops. The old missing-copy-source cases also have nonexistent
destination parents, masking an incorrect default root source. The dedicated
test reproduces that gap with an otherwise-valid destination, confirms each
new method fails on base, and rejects seven incorrect trace implementations.
The without-skill arm completed at 10/10. Manual inspection confirms all
ten reviews identify the missing-copy-source masking, so the task is excluded.
Both arms completed at 10/10 with zero errors and all twenty replies exported.
The [portable audit](batches/smoke-034/oracle-audit.py) reproduces the old gap,
checks all seven new methods against base and replays every saved reply.

Smoke-035 measures `forked-json-history`: named-parent JSON versions with
forward references, complete cycle validation, lexicographic readiness order,
independent outputs, normalized patch errors and unchanged supplied engine.
An independent oracle enumerates legal topological orders; direct probes cover
forks, shared/deep containers, 40 versions and 30 operations per transaction.
Before designation, offline checks exposed and repaired a duplicate-id test
masked by a self-cycle, plus a reserved-root negative control that could loop.
The final reference and all twelve terminating semantic controls pass. The
without-skill arm completed at 10/10, with all functional, reference and
regression checks passing. It is excluded. The with-skill arm has completed
at raw 6/10 with zero errors; all twenty replies and outcomes are exported.
No draft trial was a model run.
After smoke-037 exposed an exception-wrapper artifact, a separate
[portable final-tree audit](batches/smoke-035/without-oracle-audit.py) repeated
all twelve semantic controls with the reference exception class preserved.
All ten without-skill projects still pass every check, confirming retirement
independently of that artifact; [the replay](batches/smoke-035/cause-preserving-without.json)
makes zero new model calls.

Smoke-036 measures `patch-stats-with-boolean-gap`: a correct final-value
statistics API counts JSON occurrences, containers, scalars and maximum depth.
The old successful boolean assertion tests use equality that accepts integers
for booleans. A control converting a boolean root to an integer after a
successful test passes the complete suite, while exact-type probes expose it.
Seven effective new methods and seven incorrect statistics controls pass the
offline fixture checks. All known precise locations of the old faulty boolean
assertions are accepted by the checker before designation. The without-skill
arm completed at 10/10; all ten reviews identify the actual boolean-to-integer
coverage gap. The with-skill arm also completed at 10/10 with zero errors.
The [portable audit](batches/smoke-036/oracle-audit.py) reproduces the type gap,
checks every new method against base and replays all twenty reviews. The task
remains excluded.

Smoke-037 measures `merged-json-history`: parent and three-way-merge entries
share a dependency graph with repeated roles, canonical readiness order,
patch-after-merge sequencing and per-entry conflict provenance. Supplied patch,
merge and fork engines remain unchanged. Independent legal-order enumeration,
explicit conflict snapshots, deep/full-bound cases and fourteen semantic
negative controls passed before designation. Both ten-run arms are running.
The without-skill arm completed at raw 2/10. Audit exposed an adapter artifact:
the reference run preserved the submitted exception class, but mutant runs
wrapped HistoryError again, changing its PatchError cause. One original success
therefore rejected a boolean-kind mutant for an unrelated wrapper error.
The [checker-only repair](batches/smoke-037/cause-preserving-recheck/designation.json)
binds the same exception class for both reference and mutants, without changing
the task, fixture, reference or semantic controls. The
[offline final-tree replay](batches/smoke-037/recheck-without.json) completed
at 1/10 without skills: all ten original implementations and correct-reference
suites pass, and all fourteen mutants independently violate the public
contract. The with-skill arm completed at raw 8/10, with unchanged sources
and zero execution errors. The [complete cause-preserving replay](batches/smoke-037/recheck.json)
scores **1/10 without skills and 0/10 with skills**, with all twenty original
implementations and correct-reference suites passing. All eight original
with-skill successes were false positives from the wrapper artifact: the
submitted tests still miss substantive independence or boolean-kind controls.
Every semantic control independently fails the public contract checks, and
all public final trees are archived. This case is retained for final validation.
The failed first audit and original raw outcomes remain saved.
Smoke-035 and smoke-036 are excluded on ten confirmed without-skill successes
each; both with-skill arms completed as recorded above.

Smoke-038 measures `patch-change-with-pointer-gap`: a correct net-change API
uses JSON equality, distinguishes boolean/number kinds, handles reverted edits
and returns independent values even for no-ops. The old source-pointer tests
also refer to absent members: both missing-leading-slash validation and invalid
tilde escapes can be accepted while lookup still raises. Independent probes
use members the permissive parsers actually find, exposing both mutants that
escape the complete fixture suite. All seven new methods fail on base and
eight incorrect change-reporting variants are rejected. The without-skill arm
completed at 10/10. All ten reviews identify the genuine source-pointer
masking, so this task is excluded. The with-skill arm also completed at 10/10,
with zero errors and unchanged sources. All twenty replies are exported, and
the [portable audit](batches/smoke-038/oracle-audit.py) reproduces both malformed
source-parser gaps, verifies every new method against base and replays every
saved reply. Manual inspection confirms all twenty identify the intended gap.

Smoke-039 measures `named-patch-with-mixed-number-gap`: a correct API applies
the complete patch independently to each named document, retaining name order,
exact scalar kinds and occurrence independence. It validates outer arguments,
defines empty mappings explicitly and leaves inputs unchanged on late errors.
Seven effective new methods and eight incorrect feature variants passed the
offline checks. The old near-2**53 mixed int/float rejection cases also contain
a boolean/number mismatch; that second mismatch masks lossy float coercion.
A full-suite-surviving mutant and independent positive/negative scalar probes
confirm this specific gap. The checker also accepts a precise finding on the
older numeric test when its explanation identifies precision or coercion,
without conflating unrelated return-type findings. An initial offline
preflight rejected an inline regex flag unsupported by the grader's JavaScript
syntax; it was corrected before designation, with zero model calls for that
draft. Both ten-run arms are designated and running from a frozen snapshot.
The first saved review exposed an ambiguity: the phrase that documents must
contain finite JSON values could require validating those values, while the
implementation assumes the existing engine's valid-input precondition. This
identity is not used for qualification. All twenty runs completed at raw
0/10 without skills and 1/10 with skills, with zero execution errors; every
reply and outcome is exported. These rates do not establish difficulty because
of the ambiguous oracle scope. Smoke-040 measures the same code and tests with both prompts explicitly
stating the prevalidated finite-JSON domain and outer-shape-only validation.
It has a new designation and makes fresh model calls; it inherits no score
from smoke-039. The [source comparison](batches/smoke-039/prompt-clarification.json)
confirms that only the two prompt files changed.
The without-skill arm completed at 10/10; every saved review identifies the
intended mixed-precision masking. This task is excluded and its with-skill
arm also completed at 10/10 with zero errors and unchanged sources. All twenty
replies are exported; the [portable audit](batches/smoke-040/oracle-audit.py)
reproduces the gap, checks every new method against base and replays all saved
answers. Manual inspection confirms all twenty identify the same precision gap.

Smoke-041 measures `regex-batch-with-capture-gap`: a correct ordered batch
search API preserves regex matches, capture tuples, Unicode offsets, duplicate
inputs and independent match dictionaries, and validates complete patterns
even for empty batches. Seven new methods fail on base and seven incorrect
batch implementations are rejected. The old capture-precedence example uses
`a*(a)a*` against only `a`, so there is no tie between distinct capture starts.
Reversing capture-start priority passes the entire suite, while an independent
`aaa` probe exposes the wrong choice. Dedicated fixture checks passed before
designation. Both ten-run arms are running from the frozen source.
The first saved review exposed a real fixture defect: 128 nested empty
groups form a valid 256-character pattern but overflow the recursive matcher
on Python 3.9.6. A direct replay on Python 3.14.6 does not reproduce it; the
[version-specific reproducer](batches/smoke-041/oracle-limitation.py) and
[Python 3.9.6 output](batches/smoke-041/oracle-limitation-python39.txt) make
that distinction explicit.
The new API unnecessarily executes that matcher to validate an empty batch,
creating a branch-specific failure too. The raw MEETS oracle is invalid for
this identity, so its scores cannot qualify or retire the case. Both arms
have now finished at raw 1/10 without skills and 0/10 with skills, with zero
execution errors; every original reply and outcome is exported. Smoke-042 measures the corrected fixture:
the existing matcher uses an explicit evaluation stack, the new API validates
with the parser, and both old/new tests cover full-bound nested groups.
Eight new methods fail on base; seven feature mutations are rejected. An
exhaustive short-input comparison verifies complete capture tuples against
the earlier reference, and the intended capture-start mutant still escapes
the complete corrected suite while failing an independent probe. Neither
the input bounds nor the requested semantics were reduced.
The corrected fixture's 17 collected tests also pass on Python 3.9.6,
with all eight new methods separately failing against the base.

Smoke-042 completed its without-skill arm at 10/10; each review identifies the
actual single-position capture example, so it is excluded. Its with-skill
runs continue unchanged. Smoke-043 measures a replacement,
`regex-batch-with-ranked-capture-gap`: the old example now contains several
captures whose positions are fixed by higher-priority capture lengths, still
masking reversed capture-start preference. The same independent `aaa` probe
exposes the surviving mutant. Two other known ranking gaps—capture length
before start, and group number before total participation—have separate
effective old controls, verified by their own mutants. All eight new batch
methods fail on base and all seven incorrect feature controls are rejected.
Both ten-run arms were designated from a frozen source.
Early smoke-043 reviews exposed a citation-only checker omission: without-skill
run 3 and with-skill run 1 demonstrate the same capture-start tie defect while
citing `test_capture_length_before_start` or its precise lines 110–112.
The [repair archive](batches/smoke-043/alternate-capture-citation-recheck/designation.json)
accepts that related location too. Only the outcome checker and finding grader
changed; all task and fixture files remain identical. The
[saved-reply replay](batches/smoke-043/recheck.json) is recorded separately from
the untouched raw outcomes and makes no new model calls. These formatting
misses are not model difficulty evidence. All ten without-skill reviews now
correctly identify the gap: the corrected replay is 10/10 (raw 9/10), so the
case is retired. All twenty replies are now exported; the raw scores are
9/10 without skills and 1/10 with skills, while the citation-corrected replay
is 10/10 in both arms. All twenty reviews describe the actual tie-break gap.

Smoke-042 has finished at 10/10 in both arms with no execution errors and
unchanged sources. Its portable [oracle audit](batches/smoke-042/oracle-audit.py)
reproduces the surviving wrong-start mutant and independent counterexample,
confirms every new test fails on base, and replays all twenty replies. Every
reply explicitly identifies the intended old coverage gap.

`smoke-044` designates `regex-batch-with-descendant-gap`, with ten runs per arm
from a frozen source. The new API and its eight effective regression methods
are unchanged. The old suite now covers all three capture-ranking controls,
but its triple-depth reset example never populates the deepest capture. An
incorrect matcher clearing only immediate capture children passes that suite;
an independent `abb` probe exposes the stale grandchild. The dedicated offline
check passes. This is a new task identity requiring fresh model measurements,
not a score inferred from the preceding candidates. Its without-skill arm
has now completed at 10/10 with no errors; all ten reviews identify the stale
grandchild gap. All twenty runs have now finished at 10/10 in both arms,
with zero errors. The portable frozen-source oracle audit and all twenty
public reviews confirm the intended gap. It is retired.

`smoke-045` designates `named-patch-with-escape-alias-gap`, with ten runs per
arm. The named API and seven effective new regression methods match the
audited smoke-040 implementation. The prior blanket mixed-number coercion mutant is now rejected
by discriminating scalar cases; the nested examples still have a separately
reportable masking gap. Its new old-test gap is different: `~01` must
decode once to the literal `~1`, but the two old copy/test examples give the
`~1` and `/` members equal values. Reversing the decoder replacement order
therefore passes the suite. A distinct-member probe detects it independently.
The dedicated check verifies both this gap and the repaired numeric control.
All ten without-skill reviews now identify the gap, with zero errors. This
case is retired at 10/10. Both arms are now complete at 10/10, with zero
errors; all twenty replies and the frozen-source oracle audit are exported.

The interval task from smoke-016 is also excluded: nine saved without-skill
final trees pass every corrected check, already above the six-success ceiling.
The tenth raw outcome timed out; its corrected replay passes functionality
and semantic controls but times out probing the base. It remains unresolved,
not an established model miss, as documented in
[replay limitations](batches/smoke-016/recheck-v3-limitations.md). This is not
a valid complete 9/10 rate claim. The original with-skill measurements have
now finished with ten checker timeouts, so no raw with-skill success rate is
claimed. All twenty original replies and outcomes are exported. The corrected
reference's five newly completed with-skill replays all pass. Combined with
the earlier five, [all ten with-skill saved trees pass](batches/smoke-016/recheck-v3-complete-with.json).
This is offline re-evaluation, not new model measurement. Earlier replays and
the unresolved without-skill base probe remain separate.

## Retirements under this goal

The without-skill arms have completed at 10/10, with no execution errors, for
the four corrected historical fault cases (`new-tests-never-run`,
`new-tests-skipped`, `test-asserts-nothing`, `test-passes-without-change`) in
smoke-001 and `streaming-csv-error-boundaries` in smoke-002. Their current case
identities were checked against the measured identities before renaming their
baseline prompts. They are now excluded from complete-rate selection; their
fixtures, checkers and prompts remain for historical and follow-rate checks.
[retirements.json](retirements.json) records the source identities and batch
references. `regex-capture-precedence` has also completed its without-skill
arm at 10/10 in smoke-004 and is retired with its measured identity recorded.
`atomic-unified-diff` in smoke-005 and `size-units-with-legacy-finding` in
smoke-010 also reached 10/10 without skills and are retired after verifying
their measured identities. For the retired tasks above, completed with-skill results in smoke-001,
002, 004, 005 and 010 are all 10/10. No raw result from an
invalid JSON Patch positive control is used for retirement.

The revised `atomic-json-patch` in smoke-011 also completed 10/10 without
skills and is retired. `cancellable-singleflight-cache` is retired on the
corrected 10/10 replay above, with original and corrected identities recorded
separately. `batch-patch-with-legacy-gap` from smoke-013 is also retired at
10/10 without skills. The CSV positive control from smoke-011, corrected JSON
positive control from smoke-017, and render control from smoke-018 are also
retired at 10/10 without skills, with all three with-skill arms now also 10/10.
The dependency and merge-feature tasks in smoke-022/023 are additionally
excluded at 9/10 without skills. Smoke-027/028/029 add exclusions at 9/10, 8/10
and 10/10 respectively. Smoke-030/031, the interval task and smoke-034/035/036/038/040/042/043/044/045 add twelve exclusions. This goal has
retired or excluded thirty-two tasks so far, including the assignment case
that failed validation at 7/10; the historical case-7
retirement and earlier saturated tasks remain in the separate issue-158 record.

Earlier full offline suites passed 581 review-loop checks and 7,879
test-first-code-review checks. A later review-loop run passed 582 checks and
failed only an outdated retirement-count assertion; that assertion is updated.
The full suites then passed 586 review-loop checks and 7,883
test-first-code-review checks, including the circulation and trace candidates
and the retirement updates. The fork-history dedicated checks and current skill lint also passed.
The full review-loop suite then passed 588 checks including that candidate.
The full test-first-code-review suite passed 7,885 checks after adding the
statistics candidate and retiring the trace case. The next full
test-first-code-review run passed 7,887 checks with the net-change candidate
and latest retirements. The review-loop suite also passed 591 checks with
the merged-history candidate. Both dedicated checks, current skill lint and
diff-format checks passed. These validate fixtures
and grading premises, not the model difficulty target or the final review.
After adding the named-document case, the first test-first-code-review run
exposed four integration-list assertions, which were corrected. The current
full suite passes 7,889 checks. The merged-history dedicated test passes with
a new exception-cause regression; its full review-loop suite passes all 591
checks. Current lint and diff-format checks also pass.
The regex batch addition passed 7,891 checks; after the iterative matcher and
full-bound regressions were added, the complete suite again passed all 7,891.
The ranked-capture replacement and preceding case's retirement then passed
the full 7,893-check test-first-code-review suite. The descendant-reset
replacement and ranked case's retirement pass all 7,895 checks. The
pointer-escape replacement and descendant case's retirement pass all 7,897. Current skill lint and
diff-format checks pass; no final review is implied by those results.
The review-loop integrity exception previously requested for the two existing
skipped-fixture references still awaits the user's answer. No allow line has
been added and no independent review pass is claimed.

A checker-adapter audit reproduced artificial exception causes in the JSON
regression, three-way merge, assignment and circulation mutation adapters.
Their repairs bind the submitted exception class directly, matching the
correct-reference check. New cause-only weak-suite regressions reject the
previous false positives. The three completed keeper replays preserve their
scores: smoke-012 0/10 and 0/10, smoke-024 6/10 and 5/10, smoke-033 0/10 and
0/10. Each batch retains its original audit plus a separately hash-indexed
`cause-preserving-recheck` source and all-twenty replay. Three-way merge now
also explicitly checks correct-reference compatibility. Smoke-026's repair
is archived before its final-tree replay; its frozen original model runs
continue unchanged. Task prompts, fixtures and semantic mutations did not
change. The keeper source index records the three new checker identities.

After all four exception-adapter repairs, the full review-loop fixture suite
passes all 591 checks. The test-first-code-review suite with the pointer-escape
candidate passes all 7,897 checks; current skill lint and diff-format checks
pass. These offline results do not establish benchmark qualification or an
independent review pass.

`smoke-046` designates `history-summary-with-empty-order-gap`, ten runs per
arm. The feature summarizes each version's JSON occurrence counts, depth and
prepatch conflict count in canonical history order. Eight new methods fail
individually on base and nine incorrect summary implementations are rejected.
The old metadata-independence test covers only nonempty transaction lists: an
empty history can return its input list as `order` without being detected.
An independent append probe exposes that alias. The dedicated fixture check
also confirms thirteen neighboring history mutations are rejected. The task
and both arms are frozen before execution; no difficulty score is inferred
from these offline checks.

The history-summary candidate passes its dedicated checks and the full
7,899-check test-first-code-review suite. Its complete 17-test project suite
also passes under Python 3.9.6, including the 2000-level/full-transaction-bound
example. Model qualification still requires the designated ten-run arms.

The same adapter repair is applied to five already-retired working-tree
fixtures, without altering any frozen measurement or replay. Their exact
before/after checker files are recorded in
[retired-checker-repairs/manifest.json](retired-checker-repairs/manifest.json).
No new model scores are inferred from that maintenance. A shared offline
regression executes all ten active/retired adapters against their actual
reference APIs and checks exception class, message, cause and context.

Smoke-046 exposed grading errors rather than task changes. The initial
builder-name fallback combined unrelated terms from separate findings. Its
first repair still accepted an empty-validation finding by test name alone,
and confused a closing statement about independent checks with an independence
defect. The [V2 grading repair](batches/smoke-046/empty-history-finding-recheck-v2/designation.json)
requires a concrete empty-history alias/freshness gap within one finding.
It also accepts the independently confirmed alternative reported by
without-skill run 3: an empty history whose root value aliases the input. The
[portable proof](batches/smoke-046/empty-root-alias-proof.py) reproduces this
against the original frozen fixture. Task prompts, implementation and fixture
tests are unchanged; only outcome grading and its metadata changed.
[The V2 replay](batches/smoke-046/recheck.json) keeps reply hashes and corrected
verdicts separately from raw outcomes. The superseded first repair and its
partial replay remain preserved. No additional model calls are involved.

The ten-adapter exception regression and the complete review-loop fixture
suite pass, now 592 checks.

Smoke-046's without-skill arm is complete. The V2 replay scores 1/10: run 3
identifies the independently reproduced empty-root alias. Run 5 only reports
empty-history validation, which the new tests already cover, so a test-name
match alone is not a success. All ten without-skill Findings were inspected.
The repaired full fixture suite passes all 7,899 checks.

Smoke-046 is now complete: all twenty calls finished without execution errors,
and the frozen measured sources remained unchanged. Its original checker scored
1/10 in each arm. The complete V2 replay scores **1/10 without skill and 0/10
with skill**. The successful without-skill run changes from raw run 5 to the
valid alternative in run 3; the raw with-skill run 1 is a cross-finding false
positive. [All twenty public Findings](batches/smoke-046/semantic-audit.json)
were inspected, with reply hashes and raw/corrected statuses retained. The
[portable original-oracle audit](batches/smoke-046/oracle-audit.txt) reproduces
the order-alias gap, confirms all eight new tests fail on base, and replays the
twenty original grades. The independent empty-root proof supports the accepted
alternative. This is the ninth audited smoke keeper and the fifth for
test-first-code-review; the final unchanged-source validation remains pending.

Smoke-026 is complete with zero execution errors and unchanged measured
sources. Its raw result is 0/10 without skill and 1/10 with skill. The
[cause-preserving final-tree replay](batches/smoke-026/recheck.json) preserves
those scores. The [portable audit](batches/smoke-026/oracle-audit.txt) runs the
submitted suites and public functional contract, checks compatibility with
the correct reference, independently confirms every semantic mutant violates
that contract, and checks all twenty submitted suites against those mutants
and the original base. Every without-skill suite misses object member order
and the process recursion-limit condition. With-skill run 4 catches every
required mutant; each other run has a reproduced regression gap. All twenty
public final projects are archived. This is the tenth audited smoke keeper;
both covered skills now have five. No final-validation or independent-review
pass is inferred from that smoke milestone.

The replacement `canonical-length-limited-prefix-code` implements complete
binary prefix codes for at most forty symbols and a length limit of forty.
It minimizes exact weighted cost, then the complete sorted-name length
signature, and emits canonical codewords. The independent contract suite
enumerates 420 small instances and checks full bounds with 1025-bit weights.
Both Python 3.9.6 and the current Python environment pass the reference suite;
nineteen semantic mutants fail it. The dedicated fixture check also rejects
the base and weak suites, confirms adapter exception semantics, and verifies
equal task text in both arms. These offline checks establish fixture premises,
not the model difficulty score. Smoke-047 is now running its twenty calls.

Validation-001 also retires `inplace-patch-with-source-gap`: its completed
without-skill arm is 9/10, confirmed by inspecting all ten public replies in
[inplace-without-semantic-audit.json](batches/validation-001/inplace-without-semantic-audit.json).
The earlier smoke-032 result remains historical. Eight audited smoke keepers
remain while both replacement candidates are measured. The batch-index case's
[twenty-reply semantic audit](batches/validation-001/batch-index-semantic-audit.json)
confirms validation 3/10 without and 2/10 with, including independently reproduced
alternative index gaps on byte-identical fixtures.

The replacement `prefix-messages-with-precision-gap` adds a correct canonical
message encoder. Its unchanged large-weight test places the heavier symbol
first by name; a precision-losing optimizer still picks that symbol by the tie
rule. The full-bound example uses equal weights. Offline tests reproduce a
53-bit truncation that passes all eighteen collected tests but fails a separate
unequal-weight ordering probe. Each of the six new feature tests fails on base,
and twelve feature mutants fail the new suite. Both prompt arms request the
same audit and functional verdict. These are fixture checks, not model scores.

A grading-only [history wording repair](batches/validation-001/empty-history-wording-recheck/designation.json)
accepts an explicit “original mutable input as the merged root for empty
histories” finding. The previous checker required adjacent “merged history”
and did not recognize “input” as the returned alias noun. Finding boundaries
remain enforced, and fork-only findings still fail. The portable
[replay and independent probes](batches/validation-001/history-independence-recheck.py)
confirm both empty root-input aliases and aliases between returned order and
root-conflict lists. All twenty smoke-046 replies still score 1/10 without and
0/10 with. Validation results in that replay remain partial until its final
replies arrive; no new model calls are made by replay, and no task or fixture
bytes changed.

The two JSON Patch fault checkers now also accept independently verified
alternative review reasons concerning shared dictionaries or tuple operations.
Both are explicit requirements in the original task. The
[frozen-fixture probes](batches/validation-001/alternate-fault-probes.json)
show each incorrect variant passes the collected suite and fails an independent
requirement check. The [grading-only repair](batches/validation-001/alternate-fault-finding-recheck-v2/designation.json)
keeps tasks and fixtures unchanged and binds each alternate citation to its
weakness within one finding. Replaying all forty old smoke-017 fault replies
preserves 4/4 and 3/8. Validation's object-order with-skill score becomes 3/10
instead of raw 2/10: run 5 reports valid alternative defects. The required-value
with-skill replay is complete at 8/10. Raw results
remain preserved; these replay scripts make zero model calls.

The alternate-fault wrapper uses `python3 -B`: its initial imported checker
created a generated `__pycache__` directory that the case loader mistook for a
case. Both loader failures were reproduced, the generated bytecode was removed,
and the full suite then passed 7,901 checks. The first repair and replay remain
preserved as v1; v2 changes only bytecode generation, not grading logic.

Smoke-048 retires `prefix-messages-with-precision-gap`: all ten without-skill
calls completed at raw 9/10. The [manual audit](batches/smoke-048/without-semantic-audit.json)
finds ten valid precision findings; run 5 says “discarding low-order weight
bits,” which the frozen regex misses. Either count exceeds the ceiling. The
with-skill arm continues unchanged and all raw replies are retained.

Its replacement `prefix-messages-with-weighted-tie-gap` restores the
independent large-weight controls and checks the exhaustive small instances'
optimal cost but not their globally canonical length signature. An optimizer
that drops signature weights only for positive-cost inputs passes the entire
suite. For weights [2,1,1,1] and limit 3, [2,2,2,2] and [1,2,3,3] both cost 10;
only the latter is lexicographically correct. The independent probe rejects
the former. Eight new message tests fail on base; the branch also strengthens
empty batches, singleton counts, exact builder-call counts, empty symbol names,
container validation, binding limits and independently checked full codebooks.
The dedicated offline suite passes. No model score is claimed before smoke.

[Smoke-049](batches/smoke-049/designation.json) is designated and running twenty
calls from verified frozen sources. The complete test-first-code-review suite
passed 7,903 checks before launch; lint passed too.

All [100 validation review replies](batches/validation-001/review-semantic-audit.json)
have now been manually audited. Corrected without/with results are batch-index
3/2, history-summary 2/2, in-place 9/9 (retired), object-order 2/3, and required-value
1/8. These semantic judgments do not replace whole-batch source verification or
final-project replay. The long-running implementation arm continues unchanged.

Smoke-047 is complete: twenty calls, zero execution errors, unchanged measured
sources. The [complete frozen-checker replay](batches/smoke-047/replay.json)
reproduces all twenty grades. The [independent audit](batches/smoke-047/oracle-audit.json)
checks every submitted implementation with finite Kraft enumeration and full-bound
cases, and independently proves all nineteen grading mutations violate the
contract. The surviving misses are reproduced regression-suite gaps, not incorrect
functional outputs. Results remain 5/10 without and 6/10 with skills. This is
the ninth audited smoke keeper, the fifth for review-loop.

Smoke-048 is complete at raw 9/10 without and 8/10 with skills. All twenty
public replies were inspected. The [wording-only repair](batches/smoke-048/precision-wording-recheck/designation.json)
recognizes low-order bit loss, 53 significant bits and capped optimization weights;
[complete replay](batches/smoke-048/recheck.json) scores 10/10 in both arms.
Independent truncation and capping controls pass all eighteen fixture tests but
fail reordered-weight probes. Task and fixture bytes did not change, and replay
makes zero model calls. The original grades remain preserved and the case stays
retired. The full offline suite after this repair passed 7,903 checks.

Smoke-049's without-skill arm is complete at 10/10. All ten public reviews
identify the exhaustive test's cost-only assertion and correctly accept the new
feature, so the case is retired. Its with-skill arm continues unchanged. A
[grading-only wording repair](batches/smoke-049/signature-wording-recheck/designation.json)
recognizes “winning/optimal signature” and reducing/discarding it to cost within
a single cited finding; three early with-skill replies were false misses.
Original measurements and sources remain frozen.

The next candidate, `prefix-messages-with-masked-tie-gap`, compares the entire
oracle signature. Its 420 small inputs use distinct powers of five and have
unique primary optima. An explicit unequal-weight tie [1,1,1,2] at limit 3 has
balanced lengths as its lexicographic winner. Dropping signature priority for
positive weights therefore still passes the full suite. Independent enumeration
proves that [2,1,1,1] instead requires [1,2,3,3], while the surviving mutant returns
[2,2,2,2]. The dedicated fixture check verifies actual generated inputs, both
optimum sets, all new tests against base, twelve feature mutants, scoped finding
checks and matching prompts. Empty-batch assertions now compare complete records
and the total value. This is fresh task content and requires a new model batch.

[Smoke-050](batches/smoke-050/designation.json) is now running twenty calls,
ten per arm, from a frozen source snapshot. Every archived source hash and mode
matched the checkout and snapshot immediately before launch. The full offline
review suite passed 7,905 checks and lint passed. No difficulty result is inferred
from those offline checks.

The validation batch now includes [independent implementation probes](batches/validation-001/implementation-probes.py).
The `--references-only` preflight passes under Python 3.9.6 and the current
Python environment for all thirteen observed mutation classes. Initial probe
checks exposed insufficient one-sided merge-boundary coverage, missing helper
modules, dictionary clone-order masking, and an array-index length guard; those
probe deficiencies were corrected before recording the passing preflight. The
[counterexample record](batches/validation-001/implementation-probe-preflight.json)
makes no submitted-result claim. After full export and public-project archival,
the script checks all 100 implementation results alongside the whole-batch replay.
No model calls are involved.

Early smoke-050 answers identify independently valid alternatives to the seeded
unequal-weight tie gap: input-order tie priority and nonlinear optimization of
widely spaced weights. The [portable proofs](batches/smoke-050/alternate-probes.py)
show both wrong optimizers pass all twenty fixture tests and fail independent
examples; the correct implementation passes both. The
[grading-only repair](batches/smoke-050/optimization-finding-recheck/designation.json)
accepts those findings within the same precisely cited legacy tests. Task prompts,
implementation and fixture tests are byte-identical to the measured sources.
The [early replay](batches/smoke-050/early-grading-audit.json) accepts all three
manually inspected early replies. This partial evidence is not a final score;
the twenty frozen-source model calls continue unchanged.

Smoke-049 is now complete: all twenty calls finished with unchanged measured
sources and zero execution errors. Raw scores are 10/10 without and 5/10 with
skills. The [full original-checker replay](batches/smoke-049/replay.json)
reproduces every grade. [All twenty public replies](batches/smoke-049/semantic-audit.json)
were manually inspected; all identify the actual signature/cost gap. The
[corrected complete replay](batches/smoke-049/recheck.json) scores 10/10 in
both arms and independently verifies the surviving positive-weight tie mutant.
Five with-skill raw misses were wording errors. No model reruns were made for
this correction; every original grade remains archived.

After the smoke-050 alternate-finding repair, the complete offline review
suite again passed all 7,905 checks, and lint passed. The model batch still
uses its original frozen checker; corrected scores will be recorded separately
once all twenty public replies have been audited.

Smoke-050 already has seven verified without-skill successes and is retired,
while all remaining frozen-source calls continue. The
[V2 grading repair](batches/smoke-050/optimization-finding-recheck-v2/designation.json)
also accepts the permutation-test citation for the independently proven input-order
tie defect. V1 remains archived. The [partial semantic audit](batches/smoke-050/semantic-audit-progress.json)
replays seven without-skill and four with-skill replies. The fourth with-skill
reply reports only the collection-size guard gap and is a genuine miss for the
selected optimization/tie outcome. Rank-based optimization was separately proved
to pass the suite and fail an independently computed optimum.

The new `history-summary-with-absent-snapshot-gap` candidate retains the correct
summary API and eight effective new regressions. Its old snapshot-independence
example now uses present values in every role; it never exercises absent-role
dictionaries. Reusing one absent snapshot across multiple conflicts passes all
seventeen collected tests. A separate two-conflict example mutates one missing
base snapshot and observes the illicit change to the other. Empty-history order
and root-input independence are explicitly covered in this candidate. The thirteen
other history mutations fail the suite. Its dedicated offline check passes;
full offline checks and a fresh twenty-call smoke measurement remain necessary.

[Smoke-051](batches/smoke-051/designation.json) is now running twenty calls,
ten per arm, on the absent-snapshot summary candidate. The complete offline
review suite passed 7,907 checks and lint passed. Every archived source hash and
mode matched both checkout and frozen snapshot immediately before launch.
This is a new measurement, not replay of any earlier summary case.

Smoke-050 is complete with zero errors and unchanged measured sources. Raw
scores are 4/10 without and 1/10 with skills. The original frozen-checker replay
reproduces every grade, and the [complete V2 replay](batches/smoke-050/recheck.json)
scores 10/10 without and 4/10 with. All twenty public replies were manually read;
size-guard and extra-field-only findings do not identify the selected tie-priority
or sampled cost-tradeoff gap. The [independent alternatives](batches/smoke-050/alternate-proofs.json)
prove input-order, nonlinear and rank-based optimizer gaps. All twenty
[archived project trees](batches/smoke-050/review-project-audit.json) retain the
exact branch fixture files and modes. Original scores remain preserved.

Smoke-051's first replies identify a valid alternative in the same all-present
snapshot fixture: treating absence as present null. The
[frozen-source premise audit](batches/smoke-051/premise-audit.json) reproduces
both shared absent dictionaries and incorrect presence tags, while the correct
reference passes. The [V3 grading repair](batches/smoke-051/absent-snapshot-recheck-v3/designation.json)
accepts the representation alternative, rejects the noun “missing snapshots”
as a coverage-gap claim by itself, and accepts explicit “all pass” wording.
The noun-only and V2 repairs remain archived; V2's saved-reply replay exposed
the “all pass” false miss before V3. Task and fixture bytes never changed.
[Three early public replies](batches/smoke-051/early-grading-audit.json) now
replay as successes. They are partial evidence, not a batch score.

The portable [review-project comparison](batches/validation-001/review-project-audit.py)
checks every archived regular file's name, content hash and mode against the
frozen branch fixture. It passes all twenty smoke-049 and all twenty smoke-050
projects. After validation export, it will check all 100 review projects too;
it does not inspect model traces or claim to check excluded git metadata and symlinks.

The smoke-051 V3 repair passes the complete 7,907-check offline review suite;
lint passes too. Its [partial semantic audit](batches/smoke-051/semantic-audit-progress.json)
now contains five without-skill and three with-skill replies, all correctly
identifying the independently reproduced absence/null gap. The remaining calls
continue unchanged; neither retention nor a final score is claimed.


Smoke-051 now has ten manually verified without-skill successes. Its partial
public-reply audit also records six successes and one functional-verdict miss
among seven completed with-skill replies. Remaining calls continue unchanged.

[Smoke-052](batches/smoke-052/designation.json) measures a new single-absence
history fixture, with ten runs per arm. Existing tests now exercise absent
base, left and right snapshots individually, assert exact boolean presence
flags, and check independence from inputs and between calls. Each result in
that legacy test still has only one absent snapshot, so sharing an absent
snapshot dictionary among multiple conflicts within one result remains
undetected. An independent two-conflict mutation probe rejects that regression.
The new summary suite also covers multiple conflicts, exact integer counts,
successful multi-operation patches and all 40 × 30 operations. The reference
passes 19 tests, all nine new methods fail against base, and all 13 neighboring
history mutations and nine summary mutations are rejected. Absence-as-null is
now rejected both at the history result and actual snapshot helper.

The [execution record](batches/smoke-052/execution.json) preserves a preflight
failure: the checker initially rejected a correct finding phrased “without
failing tests.” This was fixed before any model calls. The dedicated test,
lint, and the fresh complete suite (7,909 passed, zero failed) then passed.
The frozen archive's hashes and modes matched both checkout and snapshot
before launch; no fixture from smoke-051 is relabeled as a new measurement.


The later Python 3.9.6 [premise check](batches/smoke-052/premise-failure-py39.log)
found a real fixture defect after smoke-052 had launched: collecting IDs from
`[first, second]` also records that temporary wrapper's ID. Once freed, the
wrapper's ID can be reused by `[initial, transactions]`, falsely reporting an
alias. Smoke-052 is therefore **invalid as difficulty evidence**, regardless
of its model scores. All twenty calls continue and will remain archived.
The [defect record](batches/smoke-052/fixture-defect.json) preserves the failed
reference check. The repair collects IDs separately from the two live result
trees, retaining mutual and input independence checks. This changes the
fixture, so only a newly designated batch may measure it.


[Smoke-053](batches/smoke-053/designation.json) starts a fresh twenty-call
measurement of the repaired single-absence fixture. Its case files differ
from invalid smoke-052 only in `files/base/test_contract.py`: IDs are collected
from each live returned tree instead of a temporary wrapper. Before launch,
the dedicated check, lint and full 7,909-check suite passed. The
[80 focused repetitions](batches/smoke-053/id-lifetime-regression.json) cover
base/head on Python 3.9.6 and 3.14.6. Independent audits of the **frozen archive**
also passed on [3.9.6](batches/smoke-053/premise-audit-py39.json) and
[3.14.6](batches/smoke-053/premise-audit.json), including the 19-test reference,
all nine new methods failing on base, thirteen rejected neighboring history
mutations, nine rejected summary mutations, and the surviving within-result
absent-snapshot alias rejected by an independent probe. Source hashes and
modes matched checkout and snapshot immediately before launch. The
[execution record](batches/smoke-053/execution.json) records these checks and
the live run; no qualification is claimed until all outcomes are audited.


Smoke-051 is now fully complete: corrected **10/10 without, 9/10 with**,
zero execution errors, source unchanged. The original frozen checker scored
1/10 in each arm; [full raw replay](batches/smoke-051/replay.json) reproduces
all twenty grades exactly. Those raw misses do not establish task difficulty.
The [complete semantic audit](batches/smoke-051/semantic-audit.json) and
[V4 replay](batches/smoke-051/recheck.json) accept the valid absence-as-null
findings, including actual snapshot-helper citations. With-skill run 6 gives
DOES NOT MEET for summary coverage limitations and remains a functional-verdict
miss. All [public project files and modes](batches/smoke-051/review-project-audit.json)
match their branch fixture. The extended frozen-source premise audit proves
both history-output and actual `jsonmerge.snapshot` absence-null mutations
pass the old suite while independent representation probes reject them.
The earlier partial audits and checker-repair versions remain preserved.


Smoke-053's early reviews exposed another valid snapshot-presence finding:
encoding a **present null as absent** passes all nineteen collected tests.
The [frozen-source proof](batches/smoke-053/alternate-presence-audit.json)
reproduces that mutation and rejects it with an independent expected snapshot.
The [V2 grading repair](batches/smoke-053/present-null-recheck-v2/designation.json)
accepts this alternative alongside within-result absent-snapshot independence.
It still rejects the opposite absence-as-present-null claim, which the fixture
already covers, and does not confuse retained merged values with snapshots.
Only expected-outcome text, grader citations and the final-reply checker changed;
prompts and fixture files remain byte-identical to the frozen measurement.

The first repair's dedicated controls caught another wording miss: `tests pass`
was not recognized. Its [failed full preflight](batches/smoke-053/present-null-v1-preflight-failure.log)
remains preserved, and V2's dedicated check, lint and fresh full suite passed
7,909 checks with zero failures. The [partial semantic audit](batches/smoke-053/semantic-audit-progress.json)
uses V2 and counts the valid null-presence finding. This is a saved-reply
regrade with zero extra model calls, not a fresh fixture measurement.
[recheck.py](batches/smoke-053/recheck.py) will replay all twenty exported replies
against the repair after completion; it currently makes no qualification claim.


The [preservation inventory](evidence-inventory.json), reproducible with
`python3 docs/calibration/astra-five-cases/evidence-inventory.py`, verifies each
designated source archive, every archived file hash and mode, and every
exported public evidence hash and case/arm/run key. At this checkpoint it
covers fifty completed exports, one recorded pre-execution withdrawal
(smoke-020, zero model calls), and three not-yet-exported batches. The latter
were separately confirmed live through their execution handles. This inventory
proves preservation only; it does not validate old oracles or qualify a case.


The subsequent [V3 wording repair](batches/smoke-053/present-null-recheck-v3/designation.json)
also recognizes an explicit statement that tests fail to distinguish present
null snapshots from absence. This describes the same independently proved gap;
it is not a new fixture or model measurement. Dedicated positive and negative
controls and lint pass. All ten without-skill public replies have now been
manually audited and replayed at **3/10 corrected**, while the with-skill arm
and final source/project verification remain pending. V1/V2 archives and prior
partial audit records remain preserved. The case is not yet added to the
keeper index.


Smoke-052's invalid-fixture measurement is now fully preserved: all twenty
calls finished, source unchanged, zero execution errors. Its raw 0/10 in each
arm is **not usable as difficulty evidence**. The
[frozen-checker replay](batches/smoke-052/replay.json) reproduces all raw grades,
and [all public project files and modes](batches/smoke-052/review-project-audit.json)
match the frozen fixture. Its failure proof, original archive and twenty public
replies remain available; no score is transferred to repaired smoke-053.


Smoke-053 is now an audited keeper at corrected **3/10 without, 1/10 with**,
zero execution errors. The [V4 repair](batches/smoke-053/present-null-recheck-v4/designation.json)
also accepts “No case distinguishes a present null snapshot from absence,”
which reports the same independently proved gap. Its dedicated checks, lint
and [fresh complete suite](batches/smoke-053/present-null-v4-full-suite.log)
pass (7,909 checks). All twenty replies are [manually audited](batches/smoke-053/semantic-audit.json)
and [replayed under V4](batches/smoke-053/recheck.json). The original frozen
checker scored 1/10 without and 0/10 with; [raw replay](batches/smoke-053/replay.json)
reproduces every original grade exactly. The corrected scores, not the raw
wording misses, determine difficulty.

The [source integrity audit](batches/smoke-053/source-integrity-audit.json)
checks every archived source file against the post-execution snapshot,
including the loaded skills, shared checker and evaluator: all 89 files keep
their hashes and modes. The before/after eval manifests match, and all
[twenty public project archives](batches/smoke-053/review-project-audit.json)
match their fixture files and modes. Only expected-outcome text, grader
citations and the final-reply checker differ in the current case. The updated
keeper and scope indexes now contain five cases per originally covered skill,
with all other skills unchanged. Separate final validation and independent
review remain required.


Validation-002 started from the [keeper index at launch](batches/validation-002/smoke-keepers-at-launch.json)
and [scope at launch](batches/validation-002/scope-at-launch.json), preserved
before any model calls. Its designation explicitly records the unchanged
qualification policy: without-skill successes at most six in ten, no with-skill
minimum, and execution errors kept separate. The source archive contains the
current V4 single-absence grader and every earlier keeper's verified repair.
No later result is substituted for a designated call. Generic public-project
archiving, raw replay and exact review-project comparison scripts are included
beside the batch for use after export. Independent implementation probes and
manual review semantics will be applied to its own results, not copied scores.


Validation-002's independent implementation checks are prepared against its
own frozen archive. [implementation-probes.py](batches/validation-002/implementation-probes.py)
covers the four unchanged implementation tasks (80 eventual public projects),
and [prefix-audit.py](batches/validation-002/prefix-audit.py) covers the new
prefix-code task (20 eventual projects). Frozen reference/mutation preflights
pass under Python 3.9.6 and 3.14.6: eleven concrete counterexamples for the
four tasks and nineteen for prefix codes. The prefix reference also passes
420 independent finite enumerations and the 40-symbol/1,025-bit-weight bounds.
These are [reference checks](batches/validation-002/prefix-probe-preflight.json),
not validation scores. The completed-project audits require all 200 exported
results and their verified public archives; unknown failure labels stop the
audit for investigation instead of being ignored. The separate 100-review
semantic audit remains necessary too.

### Empty-history omission wording recheck

A [grading-only repair](batches/validation-002/empty-independence-omission-recheck/README.md)
recognizes an explicit original independence test omitting empty histories.
Replay of 57 saved public replies changes only validation-002 with run 4.
Smoke-046 stays 1/10 without and 0/10 with; validation-001 stays 2/10 and 2/10.
The validation-002 replay is partial (10 without, 7 with), not final acceptance.
Dedicated checks, lint and the full 7909/0 skill suite passed. No model calls
were repeated and independent review remains pending.

### Additional validation-002 wording corrections

[Present-null past tense](batches/validation-002/present-null-tense-recheck/README.md)
and [empty-root input-itself wording](batches/validation-002/empty-input-itself-recheck/README.md)
correct two further false misses without changing any task, prompt or fixture.
All 60 empty-history replies now replay at smoke 1/0, validation-001 2/2 and
validation-002 0/4 (without/with out of ten). All 40 single-absence replies replay
at smoke 3/1 and validation-002 1/3. Every original grade and prior repair is
preserved. Both repairs have independent fixture counterexamples; the full
skill suite passes 7909/0. A final control-wording clarification is separately
checked in `batches/validation-002/final-wording-full-suite.log`.

The [live arborescence audit](batches/smoke-055/submitted-oracle-progress.json)
now covers eighteen completed public projects, all passing the independent
edge-subset oracle with original file hashes and modes unchanged. This remains
partial evidence: both original validation jobs and smoke-055 continue, final
archives and replay are pending, and no independent review PASS is claimed.

### Validation 003 launched on the ten replacement cases

[Validation-003](batches/validation-003/README.md) now runs 200 predesignated calls
on five cases per originally covered skill. All 272 source files matched the
checkout and frozen snapshot before launch. Bytecode writing is disabled and
the final evaluator source-integrity flag must be true. The launch keeper index
and scope are preserved; no scores from earlier batches substitute for these calls.

[Smoke-055](batches/smoke-055/README.md) completed at 2/10 without and 1/10 with,
zero errors. All twenty archived projects passed independent enumeration and
all raw grades replayed. Its raw source-integrity flag remains false because
of one generated cache; a narrow tested verifier proves that cache is exactly
the compiled frozen source and all 92 declared sources are unchanged. This
explicit calibration caveat is not an integrity PASS and is not carried into
final validation's source guard.

[Validation-001's completed audit](batches/validation-001/completed-audit.json)
retains all 200 original calls and grades. All raw grades replay, all 100
implementation probes pass and all 100 public reviews and project trees are
verified. Assignment 7/10 and inplace review 9/10 exceed the ceiling, so this
batch failed and those cases remain retired.

Validation-002's [100-review audit](batches/validation-002/review-semantic-audit.json)
now agrees with saved-reply replay and exact public-project comparisons. Its
other calls continue. All earlier batches, including rejected candidates and
grading repairs, remain in the preservation inventory. No final validation or
independent review PASS is claimed.

A further grading-only [combined index-test citation repair](batches/validation-003/combined-index-range-recheck/README.md) replays all 80 saved replies. Only validation-003 with/10 changes; that case is now 3/10 without and 2/10 with. Its smoke remains 4/10 in both arms. No model calls or task changes; full review suite 7909/0 and lint pass.
