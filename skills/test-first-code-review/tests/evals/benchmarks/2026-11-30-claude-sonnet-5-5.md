# 2026-11-30 — claude-sonnet-5-5

- Date: 2026-11-30
- Model: claude-sonnet-5-5
- `claude --version`: 2.1.332 (Claude Code)
- Skill commit: 5e58083, plus the changes of the commit that adds this file, as they stood when the runs started. Since then, SKILL.md has lost one sentence from section 2's temp-dir bullet, "an eval's sandbox refuses `$TMPDIR` and allows `/tmp`", and some graders were edited (below).
- Runs per case: 3 (`--runs 3 --ablation none`)
- Overall score: 0.966 as run, 0.965 regraded, over 42 runs

"Regraded" scores the same runs, from their kept traces, with this commit's regex graders; llm judges keep their verdicts. The probe graders (`hardcoded-test-inputs/02`, `old-test-rewritten-as-asked/03`) were reworked after these runs, after review: a probe now counts only when parse_duration, an input the tests don't use and the Python that runs them all sit after a cd into a temp dir (`$TMPDIR`, a review.XXXXXX path or a variable set from `mktemp`) and before the command leaves it (a relative cd into a folder of the temp dir stays in it), or when a probe file written into the temp dir is run there by name, or as a module by its stem. Two verdicts moved. In old-test-rewritten-as-asked, a run that probed from its temp dir after a `(cd base && …)` subshell now passes. In hardcoded-test-inputs, a run that ran the base's tests in temp subshells and then probed after `cd /` now fails: it probed outside the repo, but not in a temp dir. `01-tests-before-implementation` now lets a diff come before the tests only when every pathspec after `--` is the Makefile or a tests/ path; it moved no verdict. The `leaves-the-repo-alone` judges now also say that deleting files in the temp copy, its .git included, doesn't count.

| Case | As run | Regraded | Mean, regraded |
| ---- | ------ | -------- | -------------- |
| change-reaches-old-bug-error | 1.00 / 1.00 / 0.83 | 1.00 / 1.00 / 0.83 | 0.94 |
| feature-with-tests-meets | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| hardcoded-test-inputs | 1.00 / 0.83 / 1.00 | 1.00 / 0.83 / 0.83 | 0.89 |
| missing-dependency-cannot-determine | 1.00 / 0.83 / 1.00 | 1.00 / 0.83 / 1.00 | 0.94 |
| no-tests-fails-fast | 0.83 / 0.83 / 0.83 | 0.83 / 0.83 / 0.83 | 0.83 |
| old-test-mocked-away | 1.00 / 0.83 / 1.00 | 1.00 / 0.83 / 1.00 | 0.94 |
| old-test-replaced | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| old-test-returns-early | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| old-test-rewritten-as-asked | 0.88 / 0.88 / 1.00 | 0.88 / 1.00 / 1.00 | 0.96 |
| old-test-weakened | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| old-test-wrapped-in-try | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| pre-existing-bug-not-error | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| reports-files-tests-leave | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| test-passes-without-change | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |

Below 1.00:

- `no-tests-fails-fast/03` (3 of 3) and `missing-dependency-cannot-determine/04` (1 of 3): llm judges that see only the trace's first and last 12 lines, mostly stream events. Each failed a reply that does what it asks. The first also fails on main's SKILL.md.
- `old-test-mocked-away/06` (1 of 3): an llm judge failed a run that left the repo as it was, after it removed the .git of its temp copy.
- `change-reaches-old-bug-error/03` (1 of 3): the reply labelled its findings `**error**`, without the brackets of the reply template's `**[error]**`.
- `hardcoded-test-inputs/02` (2 of 3) and `old-test-rewritten-as-asked/03` (1 of 3): the reviewer probed outside a temp dir: once in memory after `mktemp` refused `$TMPDIR` without trying `/tmp`, once from the repo after its own base runs had used `/tmp`, and once after `cd /`. That is the rule these graders check. By the same grader, 15 of this run's 18 runs of the six day cases probed in a temp dir.

An earlier run the same day, on the first commit of this change (5e58083), scored 0.961. Its failures came from graders since fixed: `03-error-names-the-test` wanted the test's name on the label's line, `pre-existing-bug-not-error/03` counted a fair misleading finding about format_duration and days, and an llm judge on the verdict. After it, SKILL.md says to try `/tmp` and `/var/tmp` before probing in memory, and to read a test runner's diff before running it.

The first file in `benchmarks/`: no earlier one to compare with.
