# Benchmark glossary

The terms in [benchmark.svg](benchmark.svg), the benchmark's two measures side by side. Some names are ahead of the code: where `main` works differently today, a "Today" note says how.

![The benchmark: follow rate and complete rate](benchmark.svg)

## The benchmark

**Benchmark**: how a model is measured on the skills' cases, two ways: the follow rate and the complete rate. Each has an evaluator of its own. `bench.py` runs both and records them for the dashboard.

**`bench.py`**: runs the benchmark, as `bench.py --model <id>`, with `--vendor codex` for a Codex model; Claude Code is the default.
- It refuses a working tree with uncommitted changes, so the commit it records is the one that ran.
- It checks the pinned CLI and the other prerequisites.
- It prints how many billed runs it will make and asks before it starts.
- Then it runs both evaluators and records their reports in `site/bench.db`.

Today: `bench.py period`, with `--vendor`, `--ablation`, `--concurrency` and `--db`. `bench.py ingest` records reports that already exist.

**Benchmark run**: one run of `bench.py`, recorded as one entry in `site/bench.db`. Today it's called a period.

**Vendor**: the CLI that runs the model, Claude Code (`claude`) or Codex (`codex`).

**Model**: the model under test, `--model <id>`. It never changes the judge.

**Pinned CLI**: the CLI versions `eval_runner/pins.py` names, for Claude Code, for Codex, and for the Codex judge's model. Any other version is refused before a billed run, so a change in a CLI can't silently change what a rate means.

**Prerequisites**: what `bench.py` checks before a billed run:
- For Claude Code, `bwrap` and `socat`, which its sandbox needs.
- For Codex, `node`.
- For both:
  - PyYAML.
  - A `TMPDIR` outside `/tmp`, `/var/tmp` and the repo.
  - `ast-grep` 0.39.5 on PATH.

**Billed run**: a run that calls a paid model. CI makes none.

## Cases and runs

**Case**: one behaviour eval of a skill, a folder at `skills/<name>/tests/evals/<case>/`. Every case has `case.yaml`, `prompt.md` and `graders/`. A case may also have a scaffold, and an outcome check with a `baseline-prompt.md` beside it.

**Scaffold**: the script `case.yaml` names, usually `place-files.sh`, that builds a case's fixture.

**Fixture**: the repo a run works in, built fresh for every run by the case's scaffold. A case with no scaffold runs in an empty directory.

**Run**: one session of the model on one case, in its own fixture. Every run is billed.

## Follow rate

**Follow rate**: whether a model, with a skill loaded, follows the skill's instructions.
- It judges the process: the tools a run calls, what they print, the reply, and the files the run writes. The graders judge all of it.
- A run's follow rate is the share of its graders it passed, each grader weighted by its `weight`, which is 1 by default.
- A case's follow rate is the mean of its runs' rates.
- A run with a grader that couldn't be judged is unable, and isn't scored.

Today this is called the score.

**`follow_rate_evaluator.py`**: measures the follow rate. It runs each case three times, with the skill and its hooks loaded, sends it `prompt.md`, and grades each run. Today it's `evals.py`, to be renamed.

**`prompt.md`**: what a user of the skill types. For a user-invoked skill, that's `/<name> <arguments>`.

**Grader**: one checkable statement about a run, a file in the case's `graders/`. Its header says how the statement is checked, and its body says the same in a sentence.

**Deterministic grader**: a grader that gives the same verdict every time, with no model:
- `regex`: a pattern over the trace, the last message, or a file the run wrote.
- `tool_used`: a tool called, or not, with its input matching a pattern.
- `tool_order`: one call before another.
- `file_exists`.

Patterns are JavaScript regular expressions.

**`llm` grader**: a grader a judge model decides, as a last resort.
- It's allowed only where the skill's `tests/evals/llm-graders.txt` lists it, with why no pattern can do the job.
- Its focus is the last message or a file, never the trace.

**Judge**: the model that votes on an `llm` grader: three votes, majority wins. Each vendor judges its own runs. Claude Code uses `claude plugin eval`'s own judge, and Codex uses the judge model `eval_runner/pins.py` pins.

## Complete rate

**Complete rate**: how good a model is at the task with no skill's instructions.
- It judges the outcome only, never how the run got there.
- A case's complete rate is the share of its runs that reached the outcome.
- A run that couldn't be checked is unable, and is left out.

Today this is the outcome of the baseline arm.

**`complete_rate_evaluator.py`**: measures the complete rate.
- It runs each case that has an outcome check ten times, with no skill and no hook loaded.
- It sends each run `baseline-prompt.md`, then runs the outcome check on it.
- It runs no grader.

Today it doesn't exist. `evals.py --ablation with-without` runs these runs as its baseline arm, beside the graded runs with the skill.

**`baseline-prompt.md`**: the task, asked the way a user who never heard of the skill would ask it.
- It names no skill, slash command, `$` mention or skill script.
- It asks for what `prompt.md` implies without saying so: the requirement, what must stay, and where to leave the work.
- The user approves each one.

**Outcome check**: the case's `post-check.sh`, with a `baseline-prompt.md` beside it.
- It runs on a copy of the run's final tree.
- It checks what the task asked for by running the tree: a hidden test, the suite, files that must stay. It never checks a step a skill takes.
- It prints `ok` or `FAIL` lines, and exits 1 if any failed.
- The model never sees it. Every `post-check*` file under `tests/` is kept out of every run.
- A `post-check.sh` with no `baseline-prompt.md` beside it isn't an outcome check: it's `claude plugin eval`'s own check after a run.

**Final tree**: the files a run left in its fixture. The outcome check runs on a copy of them.

**Last message**: the model's final reply, for a task whose product is a reply, such as a review's verdict.
- The outcome check gets it in a file outside the tree's copy, whose path is in `EVAL_LAST_MESSAGE`.
- A run that left no last message gets no such file, and a check that reads one fails.

**Reached, missed, unable**: the outcome check's result for a run.
- **Reached:** it exited 0.
- **Missed:** it exited with anything else.
- **Unable:** the run left no tree to check, or the check couldn't run. An unable run is an error, and is left out of the rate.

**Reference fix**: a solution the outcome check must pass, `post-check-fix.sh`, or `post-check-fix.md` for a reply. `evals.test.sh` runs the check on it.

## The record

**`report.json`**: each evaluator's report, written to a directory under `TMPDIR`, outside the repo. It holds each case's runs, their verdicts and rates, and their tokens and time, with the runs' evidence beside it.

**`site/bench.db`**: the SQLite database of every benchmark run. Each entry records the vendor, model, CLI version, judge and commit, with token counts and duration. It has a row per case and per grader.
- It never stores transcripts, replies, prompts, or a grader's explanation or evidence.
- A benchmark run with an errored run, or a case short of its runs, is still recorded, and marked partial.
- Committing it and pushing to `main` publishes it.

**Dashboard**: `site/`, published to GitHub Pages at https://jackey8616.github.io/skills/. It reads `site/bench.db` in the browser, and shows the complete rate first, then the follow rate.

## Offline checks

**`evals.test.sh`, a skill's**: `skills/<name>/tests/evals.test.sh`, which runs no model, so CI runs it. It checks that:
- every case loads, and its fixture is what the case says;
- each grader passes and fails what it should;
- each outcome check fails where the task isn't done, and passes on its reference fix.

The `evals.test.sh` at the repo root is a different test: it tests `evals.py` and `eval_runner/`.

**`check-evals.py`**: skills-audit's check of a skill's cases, run by its `evals.test.sh`. It refuses:
- a grader that can't give the same verdict every time: an `llm` grader not in `llm-graders.txt`, or one focused on the trace;
- a grader that cites a file only `collect.py` writes;
- a pattern using syntax JavaScript lacks.

## Terms no longer used

**Period**: today's name for one benchmark run, and `bench.py`'s subcommand for it. Now it's `bench.py`, and a benchmark run.

**Arm, with the skill, without the skill**: today, two sets of runs of one case, compared on their outcome. Now the runs with the skill are the follow rate's, and the runs without it are the complete rate's. The two are no longer compared on one outcome.

**`--ablation with-without`**: today's flag for the arm without the skill. It has no counterpart: `complete_rate_evaluator.py` always runs without the skill.

**`--run-arms`**: proposed in place of `--ablation`, then dropped with arms.

**Score**: today's name for what the graders give a run and a case. Now it's the follow rate.

**Outcome, as a rate**: today's name for the share of an arm's runs that reached the outcome. Now that's the complete rate. "Outcome" stays in "outcome check".

## Open questions

- **A benchmark run's name:** what to call one benchmark run in `site/bench.db` and on the dashboard, now that "period" is gone. "Run" already means one model session.
- **One evaluator or both:** whether `bench.py` always runs both evaluators, or can run one of them.
- **Claude Code without graders:** how `complete_rate_evaluator.py` runs Claude Code without grading. Today Claude Code runs through `claude plugin eval`, which grades the case's graders. One way is a case copy with no graders, which is unverified. The other is running Claude Code another way, with its own sandbox.
- **Run counts:** whether the follow rate keeps three runs a case, and the complete rate ten.
