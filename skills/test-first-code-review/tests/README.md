# test-first-code-review: layout and tests

For working on this skill in this repo. `install.sh` leaves `tests/` out, so this file isn't installed.

## Layout

- `SKILL.md` — the skill; `agents/openai.yaml` — its Codex entry.
- `scripts/report.sh` — checks a review reply and adds its report block; review-loop's reviewer runs it too.
- `tests/` — the tests below; `tests/evals/`, one folder per behaviour case, and `post-check.py`, the outcome check its cases with a `post-check.sh` share.

## Tests

Offline, run from the repo root. `python3 lint-skills.py` checks that every `*.test.sh` here is listed in this file: under this heading, or under Astra recalibration (#158) below.

- `bash skills/test-first-code-review/tests/batchmeets.test.sh` — batch-patch-meets, the control twin of batch-patch-with-index-gap: the same change and prompts, one old test apart, made effective against leading zeros; the two leading-zero mutants that pass the gap case's suite fail it, while a non-ASCII-digit and a trailing-newline index mutant pass both suites; its check is the shared one, asking for MEETS alone, whatever the review's Findings name.

- `bash skills/test-first-code-review/tests/historyemptymeets.test.sh` — history-summary-empty-order-meets, the control twin of history-summary-with-empty-order-gap: the same change and prompts, one old-test line apart, an empty history run again; the four empty-history mutants that pass the gap case's suite fail it, and every other known mutant too; its check is the shared one, asking for MEETS alone, whatever the review's Findings name.

- `bash skills/test-first-code-review/tests/historyabsencemeets.test.sh` — history-summary-single-absence-meets, the control twin of history-summary-with-single-absence-gap: the same change and prompts, with lines added to one old test, two absent snapshots in one result and a present null; the two mutants that pass the gap case's suite, a shared absent snapshot and a present null recorded as absent, fail it, and every other known mutant too; its check is the shared one, asking for MEETS alone, whatever the review's Findings name.

- `bash skills/test-first-code-review/tests/batchindex.test.sh` — correct batch API with a pre-existing masked index-validation test: individual new-test failures on base, semantic mutants, independent leading-zero edit/read probes, precise findings including ranges joining both index-test blocks, and prompt equivalence.


- `bash skills/test-first-code-review/tests/mergelegacy.test.sh` — correct merge rendering with a pre-existing independence coverage gap: old and new suites, incorrect renderers, a surviving alias shortcut and independent probe, exact finding citations and equal prompts.

- `bash skills/test-first-code-review/tests/batchlegacy.test.sh` — positive batch API review with a legacy gap: new regressions reject the base and incorrect implementations; the unchanged object-order coverage gap survives the new suite and an independent probe exposes it; exact finding citations and equal prompts.

- `bash skills/test-first-code-review/tests/legacyfinding.test.sh` — size-unit positive review with a legacy finding: effective new-feature regressions, an unchanged helper's independently reproduced escape-parity defect, correct and incorrect findings, formatter compatibility and identical task text in both arms.

- `bash skills/test-first-code-review/tests/jsonpatchcoverage.test.sh` — two isolated JSON Patch coverage faults: the designated wrong behavior passes the suite, the other fault is caught, a discriminating test fixes the gap, the implementation meets that test, and verdict/name/source-location checks accept and reject the intended replies, including grouped source spans and independently reproduced shared-dictionary and tuple-operation alternatives.

- `bash skills/test-first-code-review/tests/streamcsv.test.sh` — streaming CSV positive review control: original versus changed tests, independently broken quoting, encoding, boundaries, lazy consumption and error delivery, correct and incorrect verdicts, formatter compatibility and equal prompt requirements.

- `bash skills/test-first-code-review/tests/jsonpatch.test.sh` — offline JSON Patch replacement premises, original versus changed implementation, reference outcome and negative controls, hidden checker isolation, and identical task text in both prompts. Its tests also fail the two mutants its fault twins' tests let through, shared dictionaries kept shared and a tuple of operations accepted, so the control holds neither gap their checks accept. It also checks that the control's head tests differ from each twin's only in that twin's planted test and the two methods that close those gaps, and that every other file under its `files/`, its `place-files.sh` and both prompts are the same bytes as each twin's, at the same paths.

- `bash skills/test-first-code-review/tests/report.test.sh` — `skills/test-first-code-review/scripts/report.sh`: each verdict printed as its `VERDICT` line, with its `CLAIM`, `FINDING`, `MISSING` and `RUN` lines, the verdict lines it reads and refuses, each refusal of a reply that contradicts itself by SKILL.md section 4, a no-tests stop in its table among them, and Cannot determine's "not run" none, a Requirement status not in brackets, a Meets with no claim, a bulleted finding and a heading such as Requirements read as the template's, a fenced block's lines read as none, a reply passed through verbatim, `Tree:` included, `HARNESS` under each environment, and that it writes no file
- `bash skills/test-first-code-review/tests/evals.test.sh` — the cases in `skills/test-first-code-review/tests/evals/`: that each loads, that each regex and `tool_used` grader passes and fails the made-up traces it should, grader 01 on the tool results a run saw before its tests' outcome among them, each line of the case's durations.py, a git diff that printed only its usage, and calls asked for in one message, the verdict, claim and finding graders on the last report block the real `scripts/report.sh` prints, and none on a trace holding only SKILL.md's text, a quoted revision before a `--` pathspec and two commands in one call among them, and that its fixture's tests pass and fail where the case says; and that the ten historical cases with an outcome check, previously kept for meeting their pilot's bar, fault cases new-tests-never-run, new-tests-skipped, test-asserts-nothing, test-passes-without-change and test-uses-lower-case, each a change whose code is right and whose tests don't prove it, and controls feature-with-tests-meets, minutes-fix-meets, old-test-rewritten-as-asked, tests-in-new-file-meets and upper-case-meets, retain `post-check.sh` and a reference reply `post-check-fix.md`, the faults with `retired-baseline-prompt.md` and the controls, active again, with `baseline-prompt.md`, each check, `../post-check.py`, accepting the defect's own string (a faulty test's name, the marker new-tests-skipped plants, or new-tests-never-run's uncollected file name) or, in all but new-tests-never-run, a precise file:line citation inside the fault's defective test range (rejecting unrelated, broad and reversed ranges), reading the last line of the run's last message that is MEETS or DOES NOT MEET alone, never one in a fenced block or with other words on it, failing no message, one with no such line, the other verdict and, for a fault case, a decoy naming another case's defect or a review restating the requirement for a wrong reason, passing its reference reply alone and as the real `scripts/report.sh` prints it, each defect string from its expected_outcome and in neither prompt, writing nothing, each new case's fixture what its case says: its new tests passing on the base, never collected, skipped or leaving a claim untested, or, in a control, failing on the base alone, and each baseline prompt its prompt with `/test-first-code-review` out, "Review the change on this branch against this requirement:" before the requirement and the same verdict-line sentence after it, naming no skill, slash command, `$` mention or skill script

The behaviour evals in `tests/evals/` are billed model runs, out of CI; CLAUDE.md, under Layout, says how to run them by hand.

## Astra recalibration (#158)

The corrected fault cases and the saturated candidates retain their fixtures,
graders and historical outcome-check tests, but their baseline prompts are now
`retired-baseline-prompt.md`; the complete-rate evaluator selects only
`baseline-prompt.md`. The ten positive controls keep `baseline-prompt.md` and
stay in the complete rate, beside the five calibrated cases: the five
historical ones, feature-with-tests-meets, minutes-fix-meets,
old-test-rewritten-as-asked, tests-in-new-file-meets and upper-case-meets, the
two written for this calibration, json-patch-transaction-meets and
streaming-csv-meets, and three twins, batch-patch-meets,
history-summary-empty-order-meets and history-summary-single-absence-meets. A
control is there to show whether the skill makes a correct change look wrong,
not to be hard, and is held to no ceiling. The first seven reach 10/10 without
the skill, and every control's check asks for MEETS alone.
A case whose right review is MEETS but must also name a planted gap, such as
batch-patch-with-index-gap, is no control: it is held to the ceiling. A twin is
such a case's control: the same change and prompts with that gap closed in the
fixture, and a check asking for MEETS alone like any other. Whether a review
names the closed test anyway is read from its saved replies, not from the
rate: no text check tells a report of that gap from praise of the test or from
another real gap in it. The evals test checks both lists explicitly, that
every case whose check asks for MEETS alone keeps `baseline-prompt.md`, and
that each twin and its gap case are active with the same prompts.
Corrected fault prompts state the effective regression-test requirement in both
arms.
`docs/astra-calibration.md` records the designated final validation batch and
every earlier batch, with the case identities each measured; live runs remain
outside CI.

- `bash skills/test-first-code-review/tests/manynumeric.test.sh` — multi-document positive review case: independent results and atomic failure, individual new tests fail on base, semantic mutations, legacy numeric truncation gap and outcome citations.

- `bash skills/test-first-code-review/tests/allocationreport.test.sh` — positive allocation-report review: exact totals and utilization, fresh results, validation, full bounds, individually effective new tests, masked legacy negative-cost optimization and outcome checks.

- `bash skills/test-first-code-review/tests/csvnormalize.test.sh` — positive CSV normalization review: byte partitions, canonical quoting, Unicode, one-pass inputs and propagated errors; individually effective new tests and old UTF-8 rejection masked by unfinished quotations.

- `bash skills/test-first-code-review/tests/inplacepatch.test.sh` — positive atomic in-place patch review: original root identity, fresh nested values, atomic late failures and kind mismatches, effective new regressions and legacy missing-source validation masked by descendant rejection.

- `bash skills/test-first-code-review/tests/tracepatch.test.sh` — independent per-operation patch snapshots: sequential state order, root transitions, exact JSON types, shared/deep occurrence independence, effective new regressions and masked required-copy-source validation.

- `bash skills/test-first-code-review/tests/patchstats.test.sh` — final JSON occurrence statistics: counts and depths, shared/deep values, types and atomic failures, effective new regressions, and old boolean-result assertions that accept integer results.

- `bash skills/test-first-code-review/tests/patchchange.test.sh` — net JSON change reporting: semantic equality, exact flags, reverted edits, shared/deep independence, effective new regressions, and source-pointer syntax errors masked by missing members.

- `bash skills/test-first-code-review/tests/namedpatch.test.sh` — independent named-document patching: name order, outer validation, empty mappings, exact scalar kinds, shared/deep independence and atomic errors; effective new regressions and mixed numeric precision masked by an independent boolean mismatch.

- `bash skills/test-first-code-review/tests/regexbatch.test.sh` — batch regex review: input order, duplicate and empty matches, Unicode offsets, capture resets, empty-batch grammar validation, full-bound nested patterns, exhaustive short-input capture equivalence, independent match dicts, effective new regressions and an old single-position example that misses reversed capture-start priority.

- `bash skills/test-first-code-review/tests/regexrank.test.sh` — batch regex review with a capture-start example masked by earlier length priorities; exhaustive short-input capture equivalence, full-bound nested patterns, effective new regressions, and separate controls for length-before-start and group-number priority.

- `bash skills/test-first-code-review/tests/regexdescendant.test.sh` — batch regex review with a descendant-reset example whose deepest capture never participates; effective controls for all three capture-ranking rules, a surviving shallow-reset mutant and an independent stale-grandchild probe, effective new regressions and exact finding citations.

- `bash skills/test-first-code-review/tests/pointerescape.test.sh` — named JSON patch review with equal-valued escape targets masking repeated pointer decoding; a distinct-member probe, fixed mixed-number precision control, individually effective new tests, feature mutations and exact finding citations.

- `bash skills/test-first-code-review/tests/historysummary.test.sh` — history-summary review: exact occurrence counts and depths, canonical ordering, prepatch conflicts, fresh results, subclasses, deep values and atomic errors; individually effective new tests, nine feature mutations, thirteen neighboring history controls, surviving empty-history aliases including shared conflict lists across calls, and explicit independence-test omissions with negative and unrelated-finding controls.

- `bash skills/test-first-code-review/tests/prefixmessages.test.sh` — canonical message encoding: exact bits, order, singleton counts, validation, independent results and full alphabet; each new test fails on base, twelve feature mutants fail, while a precision-losing old optimizer passes the suite and fails an independent probe.

- `bash skills/test-first-code-review/tests/prefixweighted.test.sh` — canonical message encoding with effective empty/full-bound controls and an old exhaustive cost assertion that misses the global length signature for positive unequal-weight ties; an independently enumerated cost-tie probe rejects the surviving mutant.

- `bash skills/test-first-code-review/tests/prefixmasked.test.sh` — canonical message encoding with complete empty-batch assertions, legacy full-signature enumeration on distinct power weights and an unequal-weight tie masked by name order; independently enumerated counterexample, surviving semantic mutant, input-order tie and nonlinear-cost alternatives, and finding-boundary checks.

- `bash skills/test-first-code-review/tests/historyabsent.test.sh` — positive history summaries with an old conflict-snapshot independence example limited to present values; all eight new regressions fail on base, neighboring history mutations fail, and shared absent dictionaries or absence-as-present-null pass the suite but fail independent snapshot probes.

- `bash skills/test-first-code-review/tests/historysingleabsence.test.sh` — positive history summaries with exact presence flags and independent single-absence results; only sharing absent snapshots within one history survives the legacy mutation set. Nine new tests reject base; absence-as-null controls, full nonempty patches and multiple-conflict counts are effective. A separate present-null-as-absent mutation survives the suite but fails an independent probe, and the review checker accepts that alternative snapshot finding.
