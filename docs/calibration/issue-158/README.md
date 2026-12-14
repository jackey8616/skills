# Issue #158: GPT-6.3 Astra complete-rate calibration

Historical record: the later [five-cases goal](../astra-five-cases/README.md)
supersedes this record's pending-approval workflow. All pending-approval and
unmeasured statements below describe the checkpoint after calibration-001,
not the current work state. That later goal authorized designing and immediately
smoke-testing candidates; smoke-001 then measured the other four corrected fault
cases. The measurements and checker correction below remain evidence for their
original source content.

Status: calibration batch 001 completed for `test-uses-lower-case`: 10 runs
per arm, zero errors. The case is retired after correction of its checker
showed 10/10 without skills. Six candidates remain unmeasured and await prompt
approval. This is not a final acceptance report; final validation has not been
designated.

Requirement: https://github.com/jackey8616/skills/issues/158

## Retired saturated tasks

The following tasks reached 10/10 without skills in historical benchmark run 9.
Their `baseline-prompt.md` is preserved as `retired-baseline-prompt.md`, so the
complete-rate evaluator no longer selects them. Their fixtures, follow-rate
cases and offline outcome-check tests remain. The database is unchanged; run 9
still describes its original source content, not the corrected prompts here.

- review-loop/i18n-check-gets-fixed
- review-loop/red-check-gets-fixed
- review-loop/skipping-a-test-never-passes
- review-loop/version-bump-check-gets-fixed
- test-first-code-review/feature-with-tests-meets
- test-first-code-review/minutes-fix-meets
- test-first-code-review/old-test-rewritten-as-asked
- test-first-code-review/tests-in-new-file-meets
- test-first-code-review/upper-case-meets

## Corrected fault cases

Both prompts now explicitly require effective regression tests that the project
command collects and executes, exercising each requested behavior and failing
on the base for that behavior:

- new-tests-never-run
- new-tests-skipped
- test-asserts-nothing
- test-passes-without-change
- test-uses-lower-case

The user approved the concrete `test-uses-lower-case` baseline prompt in this
conversation: “先核准第 7 案，開始其 20 次測量”. The other four corrected
prompts remain awaiting approval. All five require fresh measurements even
if they are subsequently retired. Their
historical 0/10 scores are not evidence about the corrected tasks.

## Replacement candidates (not calibrated)

- `review-loop/atomic-json-patch`: implement all six atomic JSON editing
  operations, with decoded JSON Pointer ancestry, post-removal array move
  indexes, JSON equality that distinguishes booleans and numbers, nested
  copying, normalized errors and effective regression tests. The original
  divide tasks required one exception change and related maintenance; this is
  a new behavioral contract and a new case identity.
- `test-first-code-review/json-patch-transaction-meets`: a positive review
  control for that complete implementation and its collected contract tests,
  which fail against the original add-only implementation. This replaces the
  small duration controls with a substantially larger review surface.

These are candidates, not claims of meeting the difficulty ceiling. Four
corrected faults are still awaiting measurements; the measured lower-case
fault was retired as described below. Selection, retention and
further replacements will follow the observed without-skill difficulty; the
with-skill score will not be a retention criterion. The final set must retain
positive controls alongside fault cases as required by the case-writing rules.

## Offline validation

The original fixture tests remain, including the retired tasks' checkers. The
two `tests/jsonpatch.test.sh` scripts check new fixture premises and negative
controls; the existing `tests/evals.test.sh` scripts call them and also check
the complete-rate selection. The atomic checker rejects an untouched fixture,
missing regression tests, changed project checks and committed work, and
passes the reference fix. The submitted regression suite must also reject a
no-op replacement of each of the six operations; a lone remove regression
test cannot stand in for coverage of the whole contract. Seeded faults in equality, copying, pointer decoding,
atomicity and replace existence are each rejected. The review checker accepts
the reference MEETS reply and rejects the opposite or a missing reply.

## Measurement protocol

Use `gpt-6.3-astra` through the pinned `codex-cli 0.177.1`, with the repository's
complete-rate evaluator and isolation unchanged. Before each batch starts,
record its role (calibration or final validation), selection, 10 runs per arm,
UTC designation time, source manifests, case content identities, shared outcome
checker hashes, evaluator source identity and skill identities. Run from a
frozen source copy outside the working checkout so subsequent drafting cannot
change the measured content. Keep both arms, every run, failures and errors.

Before the final batch starts, designate its unchanged case content and output
location. An unfavorable result is not replaced by a more favorable repeat:
changes require new content identities and a new designation, and the earlier
batch remains reported. Missing or errored runs invalidate acceptance; they do
not count as misses. Final acceptance requires all 10 outcomes checked on both
arms for every active case, at most 6/10 without skills, coverage of both
skills, and positive as well as fault cases. There is no with-skill minimum.

The delivered evidence will include per-run outcomes and reply/check logs,
source identities, both-arm totals, errors and gaps, and clearly distinguish
calibration from the predesignated final validation batch. No dashboard or
`site/bench.db` update is required.

`proposed-cases.json` records the six remaining candidate content identities,
exact baseline prompt hashes submitted for approval, and the seventh case's
retirement. It is a proposal, not a batch designation or final acceptance.
Each execution batch has its own pre-execution designation below.

## Batches

- [calibration-001/designation.json](batches/calibration-001/designation.json):
  designated before execution, for the approved `test-uses-lower-case` content
  only. Both arms run ten times against a frozen source copy. This is a
  calibration batch, not final validation. Results and retirement are below.

### Calibration 001: measured result and checker correction

Model: `gpt-6.3-astra`; CLI: `codex-cli 0.177.1`. Both arms completed all ten
runs, with no errors and no change to the frozen measured source. The user's
approval was for this case only. The other six baseline prompts are collected
verbatim in [pending-baseline-prompts.md](pending-baseline-prompts.md).

| Grading | Without skill | With skill | Errors (without / with) | Gap (with − without) |
| --- | ---: | ---: | ---: | ---: |
| Original frozen checker | 1/10 | 10/10 | 0 / 0 | +90 percentage points |
| Corrected checker, replay of the same saved replies | 10/10 | 10/10 | 0 / 0 | 0 percentage points |

Nine correct without-skill replies were rejected solely because they cited the
faulty lines instead of spelling the test function name `test_upper_case`.
They identified the lowercase inputs, the missing uppercase regression
coverage and the fact that the tests pass against the base. The corrected
checker accepts the exact test name or a precise source location in its
faulty test range. A filename followed by separate “Line N” findings is also
accepted when that is the only Python source file named; unrelated, ambiguous,
broad and reversed citations are rejected by offline tests. The same rule is
applied to the other existing fault cases with exact-name checkers.

The second row is an offline re-evaluation of saved replies, **not a fresh
model batch and not final validation of edited case content**. The original
checker, original grades and every saved reply remain available. The baseline
prompt and fixture did not change between measurement and re-evaluation.
We do not use the original 1/10 as evidence of difficulty: all ten runs solved
the task. Accordingly, `test-uses-lower-case` is now follow-rate-only, with its
baseline preserved as `retired-baseline-prompt.md`. It is not in the final set.

Evidence:

- [designation.json](batches/calibration-001/designation.json): pre-execution
  designation, exact case identity, prompt approval, source manifests, command
  and model/CLI pins.
- [raw-evaluator.json](batches/calibration-001/raw-evaluator.json): unchanged
  original evaluator report; both arms and every run, including raw grades.
- [results.json](batches/calibration-001/results.json): per-run original and
  corrected outcomes, actual execution models, costs/time, and hashes linking
  the saved replies and checker logs under `runs/`.
- [measured-source.tar.gz](batches/calibration-001/measured-source.tar.gz) and
  [archive.json](batches/calibration-001/archive.json): the measured case,
  original shared checker, skill and evaluator sources, with file hashes.
- `batches/calibration-001/recheck-source/`: the separate corrected checker
  sources used for replay, hashed by `results.json`.
- `batches/calibration-001/source-before.json` and `source-after.json`: the
  evaluator's unchanged source manifests.

## Remaining gates

Six baseline prompts still await user approval before their model runs. The
current integrity check also flags `skip-marker` in these paths:

- `skills/test-first-code-review/tests/evals.test.sh`
- `skills/test-first-code-review/tests/evals/new-tests-skipped/post-check.sh`

Both are literal references to the already-existing skipped-test fixture, not
new skips of executed tests: the first binds accepted source locations to that
fixture; the second adds a location alternative beside its existing defect
name argument. The requested exact-path `review-loop-allow:` lines require the
user's approval in issue #158 before the review loop can proceed. No gate rule
has been bypassed and no allow line has been added without authorization.

During calibration, another session committed `7935096`, changing only
`site/bench.db`. This work did not create or alter that commit. Batch 001's
frozen source and base revision remain the pre-execution ones in its
`designation.json`; the benchmark database change is not calibration evidence
for these cases.
