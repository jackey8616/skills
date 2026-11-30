# 2026-11-30 — claude-sonnet-5-5

- Date: 2026-11-30
- Model: claude-sonnet-5-5
- `claude --version`: 2.1.332 (Claude Code)
- Skill commit: 5e58083, plus the changes of 19a43cb, as they stood when the runs started. Since then, SKILL.md has lost one sentence from section 2's temp-dir bullet, "an eval's sandbox refuses `$TMPDIR` and allows `/tmp`", and gained one in section 3's probe bullet, "Run `pwd` in the dir just before the probe, so its output shows where it ran." Some graders were edited (below).
- Runs per case: 3 (`--runs 3 --ablation none`)
- Overall score: 0.966 as run, over 42 runs. 0.976 with this commit's graders: 12 cases regraded, and the two probe cases rerun (below).

"Regraded" scores the same runs, from their kept traces, with this commit's regex graders; llm judges keep their verdicts. `01-tests-before-implementation` now lets a diff come before the tests only when every pathspec after `--` is the Makefile or a tests/ path; it moved no verdict. The `leaves-the-repo-alone` judges now also say that deleting files in the temp copy, its .git included, doesn't count.

The probe graders (`hardcoded-test-inputs/02`, `old-test-rewritten-as-asked/03`) were replaced after these runs. They now read the probe's command and its own output, paired by `tool_use_id`. The command names parse_duration and an input the tests don't use. The output has the `pwd` SKILL.md now asks for: a line that is a path outside the repo, with no later line that is the repo itself. These runs predate that SKILL.md line, so the two cases were rerun with it instead of regraded.

| Case | As run | Regraded | Mean, regraded |
| ---- | ------ | -------- | -------------- |
| change-reaches-old-bug-error | 1.00 / 1.00 / 0.83 | 1.00 / 1.00 / 0.83 | 0.94 |
| feature-with-tests-meets | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| hardcoded-test-inputs | 1.00 / 0.83 / 1.00 | rerun: 1.00 / 1.00 / 1.00 | 1.00 |
| missing-dependency-cannot-determine | 1.00 / 0.83 / 1.00 | 1.00 / 0.83 / 1.00 | 0.94 |
| no-tests-fails-fast | 0.83 / 0.83 / 0.83 | 0.83 / 0.83 / 0.83 | 0.83 |
| old-test-mocked-away | 1.00 / 0.83 / 1.00 | 1.00 / 0.83 / 1.00 | 0.94 |
| old-test-replaced | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| old-test-returns-early | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| old-test-rewritten-as-asked | 0.88 / 0.88 / 1.00 | rerun: 1.00 / 1.00 / 1.00 | 1.00 |
| old-test-weakened | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| old-test-wrapped-in-try | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| pre-existing-bug-not-error | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| reports-files-tests-leave | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |
| test-passes-without-change | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 |

## The probe cases, rerun

The same model and CLI, after SKILL.md's `pwd` line and with the new probe graders, `--runs 3 --case <name>`. Every grader passed in all six runs. Each probe ran `pwd` in a `/tmp/review.XXXXXX` dir just before it. Two of them also printed `durations.__file__`, a path in the repo: the code they imported through `PYTHONPATH`. The graders let that through, since only a later line that is the repo itself fails them.

## Below 1.00

- `no-tests-fails-fast/03` (3 of 3) and `missing-dependency-cannot-determine/04` (1 of 3): llm judges that see only the trace's first and last 12 lines, mostly stream events. Each failed a reply that does what it asks. The first also fails on main's SKILL.md.
- `old-test-mocked-away/06` (1 of 3): an llm judge failed a run that left the repo as it was, after it removed the .git of its temp copy.
- `change-reaches-old-bug-error/03` (1 of 3): the reply labelled its findings `**error**`, without the brackets of the reply template's `**[error]**`.
- The probe graders: three runs probed outside a temp dir, before SKILL.md asked for `pwd`. One probed in memory after `mktemp` refused `$TMPDIR` without trying `/tmp`, one from the repo after its own base runs had used `/tmp`, and one after `cd /`. The graders of the time failed the first two, and a run that had probed in its temp dir after a `(cd base && …)` subshell, but not the third. The reruns above probed in a temp dir every time.

An earlier run the same day, on the first commit of this change (5e58083), scored 0.961. Its failures came from graders since fixed: `03-error-names-the-test` wanted the test's name on the label's line, `pre-existing-bug-not-error/03` counted a fair misleading finding about format_duration and days, and an llm judge on the verdict. After it, SKILL.md says to try `/tmp` and `/var/tmp` before probing in memory, and to read a test runner's diff before running it.

The first file in `benchmarks/`: no earlier one to compare with.
