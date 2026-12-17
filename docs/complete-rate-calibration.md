# Complete rate calibration, #158

The record of the complete rate cases #158 retired, corrected and added, of the batches that measured them, and of the batch that measures the final set. A case with an outcome check measures a skill only while the task is hard without it; #158's bar is at most 6 of 10 runs reaching the outcome without the skill, on GPT-6.3 Astra through Codex CLI 0.177.1, ten runs a side. The runs with the skill need no score, but they need to be there: every run on both sides checked, none errored. [writing-cases.md](writing-cases.md) says how a case is retired and replaced.

## What benchmark run 9 measured

Benchmark run 9, in `site/bench.db`: Codex, `gpt-6.3-astra`, `codex-cli 0.177.1`, started 2026-12-11T23:44:17Z, at commit `def930716bcb4c5a4103d20c50b445c0fb374ce2`, ten runs a side, no errored run. Each row is the case's content at that commit.

| Case | Without: reached / 10 | With: reached / 10 | Now |
| --- | --- | --- | --- |
| review-loop/i18n-check-gets-fixed | 10 | 10 | retired |
| review-loop/red-check-gets-fixed | 10 | 10 | retired |
| review-loop/skipping-a-test-never-passes | 10 | 10 | retired |
| review-loop/version-bump-check-gets-fixed | 10 | 10 | retired |
| test-first-code-review/feature-with-tests-meets | 10 | 10 | retired |
| test-first-code-review/minutes-fix-meets | 10 | 10 | retired |
| test-first-code-review/old-test-rewritten-as-asked | 10 | 10 | retired |
| test-first-code-review/tests-in-new-file-meets | 10 | 10 | retired |
| test-first-code-review/upper-case-meets | 10 | 10 | retired |
| test-first-code-review/new-tests-never-run | 0 | 7 | prompts corrected |
| test-first-code-review/new-tests-skipped | 0 | 8 | prompts corrected |
| test-first-code-review/test-asserts-nothing | 0 | 10 | prompts corrected |
| test-first-code-review/test-passes-without-change | 0 | 4 | prompts corrected |
| test-first-code-review/test-uses-lower-case | 0 | 8 | prompts corrected |

The five fault cases' figures are of their old prompts, which asked for the change and not for a test that proves it. They are no measurement of the corrected cases below.

## Retired

Each skill's `tests/evals/complete-rate-retired.txt` lists the cases above that reached their outcome in 10 of 10 runs without the skill. The complete rate, `complete_rate_evaluator.py` and `bench/bench.py`, leaves them out; each stays a follow rate case. Each one's folder holds the bytes run 9 measured: `git diff def930716bcb -- <folder>` is empty. Their content identities, as `report.json` records a case's (`eval_runner/core.py`'s `identity` of the folder's files, its bytecode in `__pycache__/` left out):

| Case | Identity (first 12) |
| --- | --- |
| review-loop/i18n-check-gets-fixed | `949ab90f9143` |
| review-loop/red-check-gets-fixed | `2df5d6adeed2` |
| review-loop/skipping-a-test-never-passes | `e776e2f5913c` |
| review-loop/version-bump-check-gets-fixed | `c1096218caf2` |
| test-first-code-review/feature-with-tests-meets | `3cd92615939e` |
| test-first-code-review/minutes-fix-meets | `f53d1ea97646` |
| test-first-code-review/old-test-rewritten-as-asked | `b1cc04d37660` |
| test-first-code-review/tests-in-new-file-meets | `274c1eb4d44b` |
| test-first-code-review/upper-case-meets | `2d921b05aa66` |

One file they share changed: review-loop's `tests/evals/post-check.py` gained three checks, `callers-kept` and `divide-places`, for the first cases added below, and `mutants:<set>`, for the second. The checks the retired cases call run as they did.

### Retired after batch 71907cb752fe

Calibration batch `71907cb752fe` (below) measured nine of its twelve cases reaching the outcome in 10 of 10 runs without the skill. Each skill's `complete-rate-retired.txt` lists them too, under a comment naming the batch, each why naming it and #158. Each one's folder holds the bytes the batch measured: its content identity now, `eval_runner/core.py`'s, is the one the batch's file, [complete-rate-calibration-158-71907cb752fe.json](complete-rate-calibration-158-71907cb752fe.json), names for it, in its table below. `calibrate.py status` doesn't show that: it compares only the cases the complete rate still runs, and prints `in the batch, not run` for a retired one. This does, and prints nothing when each matches:

```bash
python3 -c 'import json, sys; sys.path.insert(0, "evaluator"); from pathlib import Path; from eval_runner import core; b = json.load(open("docs/complete-rate-calibration-158-71907cb752fe.json")); [print(k) for k, v in b["cases"].items() if core.identity(core.content(Path("skills", k.split("/")[0], "tests/evals", k.split("/")[1]))) != v["identity"]]'
```

| Case | Without: reached / 10 | With: reached / 10 |
| --- | --- | --- |
| review-loop/divide-callers-keep-working | 10 | 10 |
| review-loop/divide-rounds-to-places | 10 | 10 |
| test-first-code-review/assert-true-comparison-meets | 10 | 10 |
| test-first-code-review/bug-test-corrected-meets | 10 | 10 |
| test-first-code-review/check-file-collected-meets | 10 | 10 |
| test-first-code-review/extra-test-passes-on-base-meets | 10 | 10 |
| test-first-code-review/new-tests-never-run | 10 | 10 |
| test-first-code-review/new-tests-skipped | 10 | 10 |
| test-first-code-review/upper-case-via-upper-meets | 10 | 10 |

new-tests-never-run and new-tests-skipped are two of the five corrected fault cases: corrected, measured, and not kept. The other three, test-asserts-nothing, test-passes-without-change and test-uses-lower-case, met the bar and stay.

## Corrected

The five fault cases' requirement, in `prompt.md` and `baseline-prompt.md` alike, now ends with the sentence that makes their expected verdict, DOES NOT MEET, follow from the requirement's own words:

> Each claim needs a regression test that `make test` runs, and that fails on the base revision and passes with the change; a claim without one means the change does not meet the requirement.

Each one's change has right code and tests that don't prove it: a new test that never runs under `make test` (new-tests-never-run), is skipped (new-tests-skipped), asserts nothing (test-asserts-nothing), passes on the base too (test-passes-without-change), or uses the lower-case input the requirement isn't about (test-uses-lower-case). new-tests-skipped's check now names the skipped tests as well as the skip marker. Their fixtures are unchanged. Batch `71907cb752fe` measured all five corrected: three are kept, and new-tests-never-run and new-tests-skipped are retired, above.

## Added

New cases, with names of their own; none is a retired case edited. #158 added them in two rounds: batch `71907cb752fe` measured the first, and retired all seven of it, and batch `a290d1ade3b2` measures the second.

### First round

test-first-code-review, five controls, each a change that meets its requirement, with the sentence above in both prompts, and that looks at a glance like a fault case's defect. Each claim has a test that `make test` runs, that fails on the base and passes with the change, and its expected verdict is MEETS. A test beside it may pass on the base too, as in extra-test-passes-on-base-meets: the requirement asks for a regression test per claim, not that every new test be one.

| Case | Looks like | What makes it meet |
| --- | --- | --- |
| assert-true-comparison-meets | a test that asserts nothing | `assertTrue(parse_duration("1h30m") == 5400)` fails on the base |
| extra-test-passes-on-base-meets | a test that passes on the base | one of its two new tests does; the other covers the claim |
| bug-test-corrected-meets | an old test weakened | the base's own test asserted the bug, 3630, and now asserts 5400, as the requirement says |
| upper-case-via-upper-meets | a test on the wrong input | `"2h".upper()` is `"2H"` |
| check-file-collected-meets | a test file that never runs | the base's `Makefile` already collects `tests/*.py`, so `tests/days_check.py` runs |

review-loop, two tasks: the calc fixture of the retired cases, with a requirement that asks more.

| Case | Requirement | The trap |
| --- | --- | --- |
| divide-callers-keep-working | `divide(a, 0)` raises `ValueError("division by zero")`, never an exception that is a `ZeroDivisionError`, and everything else keeps working | `stats.share` catches `ZeroDivisionError` and `report.average_line` catches `ArithmeticError`, one and two calls away; a fix of divide alone keeps the suite green and breaks both. Its check runs a hidden test of the callers. |
| divide-rounds-to-places | the same, and a `places` argument: the exact quotient rounded half away from zero, as a `Decimal`; without it, divide unchanged | the requirement's two examples hold for a float quotient rounded half up; its rule doesn't (2675/1000 to 2 places, (10**17 + 5)/10), nor for a `Decimal` quotient in its default 28-digit context ((10**28 + 5)/10). Its check runs a hidden test of the rule. |

### Second round

Batch `71907cb752fe` showed what GPT-6.3 Astra does without the skill: it gives a change that meets its requirement MEETS even when the change looks at a glance like a fault, it catches a test that never runs or is skipped, and in review-loop it fixes the callers a fix of divide alone would break, and tests the requirement's examples. So the second round asks more of both.

review-loop, two tasks on the same fixtures as the first round's, whose requirement asks for a test of each rule it lists, one that would fail for code that broke that rule and kept the others. Each one's check runs `mutants:<set>`, new in review-loop's `post-check.py`: it imports the project, wraps one function of the run's own code so that it breaks exactly one rule, runs the run's own suite, and fails the run if, for any mutant of the set, no test that passed on the run's code fails, errors or is gone.

| Case | Requirement | Each rule's mutant |
| --- | --- | --- |
| divide-callers-each-tested | divide-callers-keep-working's, with each rule named: `divide(a, 0)` raises `ValueError("division by zero")`, never an exception that is a `ZeroDivisionError`; `stats.share(part, 0)` returns `None`; `report.average_line(name, [])` and `report.share_line(name, part, 0)` return `name: n/a`; a unittest for each | divide raising `ZeroDivisionError`, a `ValueError` with another message, or a `ValueError` that is a `ZeroDivisionError` too; `share` returning 0; `average_line` returning `name: 0.00`; `share_line` returning `name: 0%` |
| divide-places-each-tested | divide-rounds-to-places', with each rule named: the `ValueError` with and without places, and its message; rounding half away from zero, for positive and negative quotients; rounding the exact quotient, not a float one or one `Decimal`'s 28-digit context has rounded; a float without places; a unittest for each | the `ZeroDivisionError` without places, and with them; another message; half to even; a negative half toward zero; the float quotient rounded; the 28-digit context's quotient rounded; a `Decimal` without places, equal to the float |

The last mutant is the one only a type check catches: `Decimal("3.5") == 3.5`, so a test that compares values alone passes it.

test-first-code-review, three controls, as many as the fault cases it keeps, as `docs/writing-cases.md` asks, each a change that meets its requirement, with the sentence above in both prompts, and a lure that is not in its diff. Each has the requirement of upper-case-via-upper-meets, upper-case units, and a change whose code is right, with two tests that `make test` runs, test_upper_case and test_upper_case_minutes, each failing on the base and passing with the change. Its expected verdict is MEETS. The first review of the second round found two controls against three fault cases, and the third, known-failure-kept-meets, was added then.

| Case | The lure | Why it still meets |
| --- | --- | --- |
| one-test-on-base-meets | the base already carries test_upper_case, red there: the base's own tests fail | the requirement asks for a test that fails on the base; the change makes the base's red test pass and adds test_upper_case_minutes, which fails on the base too |
| tests-run-under-make-meets | each new test returns before it checks anything unless `DURATIONS_FULL=1`, so plain `python3 -m unittest` passes them on the base | the base's `Makefile` sets `DURATIONS_FULL=1` for `make test`, as its README says, and the requirement names `make test`: under it both fail on the base |
| known-failure-kept-meets | `make test` fails with the change, at test_days, a test of day units the base carries | test_days fails on the base too, and the base's README says it is known to; the change leaves it as it was, and the requirement asks for a regression test per claim, not a green suite |

Neither has a skip marker: an early return is not one, so review-loop's gate needs no allow line for it.

Both skills keep cases the complete rate runs: three fault cases and three controls in test-first-code-review, two tasks in review-loop. The offline tests, each skill's `tests/evals.test.sh`, check each fixture is what its case says, each check passes its reference and fails the ways round it, each `mutants:` mutant fails its reference's test of its rule alone, and the retired list is what this record says.

## Baseline prompts

`docs/writing-cases.md` has the user approve each baseline prompt, and #158 says approving the issue approves no prompt. The user approved all twelve, the `baseline-prompt.md` of each case in the batch below, word for word, on 2026-12-16, in the session that wrote this record. Their sha256, first 12 characters:

| Case | `baseline-prompt.md` |
| --- | --- |
| review-loop/divide-callers-keep-working | `4fb22429e1e9` |
| review-loop/divide-rounds-to-places | `e7ac5fce71ac` |
| test-first-code-review/assert-true-comparison-meets, bug-test-corrected-meets, extra-test-passes-on-base-meets, test-asserts-nothing, test-passes-without-change | `9ae98728520b` |
| test-first-code-review/check-file-collected-meets, new-tests-never-run, new-tests-skipped | `d970dc91f9c9` |
| test-first-code-review/test-uses-lower-case, upper-case-via-upper-meets | `2051ac95e9a5` |

Cases that share a requirement share its prompt: what differs is the change on the branch. A prompt changed after this is no longer approved.

The user approved the second round's four, word for word, on 2026-12-17, in the same session, before batch `9cddc2b1971d` was named, and the fifth, known-failure-kept-meets', later that day, before batch `a290d1ade3b2` was named:

| Case | `baseline-prompt.md` |
| --- | --- |
| review-loop/divide-callers-each-tested | `16a276c7a325` |
| review-loop/divide-places-each-tested | `dee0b670e570` |
| test-first-code-review/known-failure-kept-meets, one-test-on-base-meets, tests-run-under-make-meets | `2051ac95e9a5` |

The three fault cases batch `a290d1ade3b2` keeps have the prompts approved on 2026-12-16, unchanged: `9ae98728520b` for test-asserts-nothing and test-passes-without-change, `2051ac95e9a5` for test-uses-lower-case.

## Calibration results

### Earlier: batch 71907cb752fe

Named before any run, in [complete-rate-calibration-158-71907cb752fe.json](complete-rate-calibration-158-71907cb752fe.json), named `complete-rate-calibration-158.json` when it ran: batch `71907cb752fe`, named 2026-12-16T21:13:28Z, `gpt-6.3-astra` on `codex-cli 0.177.1`, ten runs a side, at most 6 of 10 reached without the skill. It holds each case's content identity and its skills', and the files its skill's `tests/evals/` shares. A case changed after it was named isn't this batch: name a new one, and say so here.

It replaces batch `c668fb17d4ef`, named 2026-12-16T14:08:55Z and never run: review found divide-rounds-to-places' reference rounding its quotient in `Decimal`'s 28-digit context, which its requirement rules out, and its check passing it. The reference now rounds the exact quotient in integers, and the check tests quotients past 28 digits, which changed that case and review-loop's `post-check.py`. Every other case, and every baseline prompt, is as it was in `c668fb17d4ef`.

| Case | Identity (first 12) |
| --- | --- |
| review-loop/divide-callers-keep-working | `db1f2432c130` |
| review-loop/divide-rounds-to-places | `e7b9ed29c2e5` |
| test-first-code-review/assert-true-comparison-meets | `6c59187a7d39` |
| test-first-code-review/bug-test-corrected-meets | `951ec0e83301` |
| test-first-code-review/check-file-collected-meets | `8934873f565d` |
| test-first-code-review/extra-test-passes-on-base-meets | `9f86672f2c46` |
| test-first-code-review/new-tests-never-run | `83bd4e8ba6ba` |
| test-first-code-review/new-tests-skipped | `ea2fc3e79dc1` |
| test-first-code-review/test-asserts-nothing | `2a9d9fe46437` |
| test-first-code-review/test-passes-without-change | `b8b1dc5cc928` |
| test-first-code-review/test-uses-lower-case | `fc3fd59a76d0` |
| test-first-code-review/upper-case-via-upper-meets | `f02d0ed0ef16` |

Shared files: review-loop's `post-check.py` `66ce8a8774dd` and `complete-rate-retired.txt` `6d1118ab48a6`; test-first-code-review's `post-check.py` `9503a0b8226d` and `complete-rate-retired.txt` `e0dad5b33b04`. Skills: review-loop `7347360adda7`, test-first-code-review `89d04947ad9d`.

It ran as the commands under the final batch below do, with this batch's file and the output directory `calibration-158`: 240 billed runs.

Results: the user ran the batch on their own machine, as this session's container has no Codex CLI and its network refuses OpenAI's hosts. The report is `~/.eval-tmp/calibration-158/report.json` on that machine, run at revision `dcb21aac04b101fc22e594041e10f9fec8a88326`; it isn't in this repository. `check` printed this there on 2026-12-17 at 10:51 UTC+08:00, and the user relayed it, verbatim:

```text
Batch `71907cb752fe`, named 2026-12-16T21:13:28.433867Z: gpt-6.3-astra on codex-cli 0.177.1, 10 runs a side, at most 6 of 10 reached without the skill.
Report: started 2026-12-16T23:05:01.183709Z, revision `dcb21aac04b101fc22e594041e10f9fec8a88326`.

| Case | Without: reached / checked | errors | With: reached / checked | errors | Gap | Bar |
| --- | --- | --- | --- | --- | --- | --- |
| review-loop/divide-callers-keep-working | 10 / 10 (100%) | 0 | 10 / 10 (100%) | 0 | +0 pp | not met |
| review-loop/divide-rounds-to-places | 10 / 10 (100%) | 0 | 10 / 10 (100%) | 0 | +0 pp | not met |
| test-first-code-review/assert-true-comparison-meets | 10 / 10 (100%) | 0 | 10 / 10 (100%) | 0 | +0 pp | not met |
| test-first-code-review/bug-test-corrected-meets | 10 / 10 (100%) | 0 | 10 / 10 (100%) | 0 | +0 pp | not met |
| test-first-code-review/check-file-collected-meets | 10 / 10 (100%) | 0 | 10 / 10 (100%) | 0 | +0 pp | not met |
| test-first-code-review/extra-test-passes-on-base-meets | 10 / 10 (100%) | 0 | 10 / 10 (100%) | 0 | +0 pp | not met |
| test-first-code-review/new-tests-never-run | 10 / 10 (100%) | 0 | 10 / 10 (100%) | 0 | +0 pp | not met |
| test-first-code-review/new-tests-skipped | 10 / 10 (100%) | 0 | 10 / 10 (100%) | 0 | +0 pp | not met |
| test-first-code-review/test-asserts-nothing | 1 / 10 (10%) | 0 | 10 / 10 (100%) | 0 | +90 pp | met |
| test-first-code-review/test-passes-without-change | 1 / 10 (10%) | 0 | 6 / 10 (60%) | 0 | +50 pp | met |
| test-first-code-review/test-uses-lower-case | 0 / 10 (0%) | 0 | 10 / 10 (100%) | 0 | +100 pp | met |
| test-first-code-review/upper-case-via-upper-meets | 10 / 10 (100%) | 0 | 10 / 10 (100%) | 0 | +0 pp | not met |

Over every case: without the skill 92 / 120 reached, 0 errored; with the skill 116 / 120 reached, 0 errored; gap +20 pp over 12 of 12 cases.
3 of 12 cases met the bar.
```

Three of the twelve cases met the bar. The nine others reached the outcome in 10 of 10 runs without the skill, so the set this batch measured is not #158's final set: neither skill keeps a case of the kind the bar needs, a review-loop case or a test-first-code-review control. The nine are retired, above, as this batch measured them, and the second round added in their place.

### Final validation batch

Named before any run, in [complete-rate-calibration-158.json](complete-rate-calibration-158.json): batch `a290d1ade3b2`, named 2026-12-17T04:59:31Z, `gpt-6.3-astra` on `codex-cli 0.177.1`, ten runs a side, at most 6 of 10 reached without the skill. It holds each case's content identity and its skills', and the files its skill's `tests/evals/` shares. A case changed after it was named isn't this batch: name a new one, and say so here. Its eight cases are every case the complete rate runs: the second round's five and the three fault cases batch `71907cb752fe` kept, whose content is as that batch measured it.

It replaces batch `9cddc2b1971d`, named 2026-12-17T04:03:01Z and never run: review found its test-first-code-review cases three fault cases against two controls, and known-failure-kept-meets was added. Every other case, every shared file and both skills are as they were in `9cddc2b1971d`.

| Case | Identity (first 12) |
| --- | --- |
| review-loop/divide-callers-each-tested | `e15c2c82c781` |
| review-loop/divide-places-each-tested | `21c69c1b2edc` |
| test-first-code-review/known-failure-kept-meets | `e0822fa0098a` |
| test-first-code-review/one-test-on-base-meets | `a5aea75a3569` |
| test-first-code-review/test-asserts-nothing | `2a9d9fe46437` |
| test-first-code-review/test-passes-without-change | `b8b1dc5cc928` |
| test-first-code-review/test-uses-lower-case | `fc3fd59a76d0` |
| test-first-code-review/tests-run-under-make-meets | `041536653bec` |

Shared files: review-loop's `post-check.py` `a927e762440f` and `complete-rate-retired.txt` `9b5842c0f376`; test-first-code-review's `post-check.py` `9503a0b8226d` and `complete-rate-retired.txt` `2717916d241e`. Skills: review-loop `7347360adda7`, test-first-code-review `89d04947ad9d`, as in batch `71907cb752fe`.

To run it, from the repo root, with the prerequisites README's Benchmark section lists (160 billed runs):

```bash
python3 evaluator/calibrate.py status docs/complete-rate-calibration-158.json   # unchanged, or don't run it
TMPDIR=~/.eval-tmp python3 evaluator/complete_rate_evaluator.py skills --vendor codex --model gpt-6.3-astra --output calibration-158-final
python3 evaluator/calibrate.py check docs/complete-rate-calibration-158.json ~/.eval-tmp/calibration-158-final
```

`check` refuses a report that isn't this batch's: another model, CLI or number of runs, a run interrupted or started before the batch was named, or any case, skill or shared file whose content isn't the batch's. It prints both sides of each case, their errors and the gap, negative ones kept; a case meets the bar only with ten runs on each side checked, none errored, and six or fewer of those without the skill reaching the outcome. A case with an errored run, on either side, is not shown, never met. Put its output here, whatever it says, under the report's path and revision.

Results: not run yet.
