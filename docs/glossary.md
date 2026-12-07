# Benchmark glossary

The terms in [benchmark.svg](benchmark.svg), the benchmark's two measures side by side.

![The benchmark: follow rate and complete rate](benchmark.svg)

| Term | Part | Meaning |
| ---- | ---- | ------- |
| Benchmark | Benchmark | How a model is measured on the skills' cases, two ways: the follow rate and the complete rate, each with an evaluator of its own. |
| `bench.py` | Benchmark | Runs the benchmark: `bench.py --model <id>`, with `--vendor codex` for a Codex model (Claude Code is the default). It refuses a working tree with uncommitted changes, checks the pinned CLI and the prerequisites, and asks before any billed run. Then it runs both evaluators and records their reports in `site/bench.db`. |
| Benchmark run | Benchmark | One run of `bench.py`, recorded as one entry in `site/bench.db`. |
| Vendor | Benchmark | The CLI that runs the model: Claude Code (`claude`) or Codex (`codex`). |
| Model | Benchmark | The model under test, `--model <id>`. It never changes the judge. |
| Pinned CLI | Benchmark | The CLI versions `eval_runner/pins.py` names, for Claude Code, for Codex, and for the Codex judge's model. Any other version is refused before a billed run. |
| Prerequisites | Benchmark | What `bench.py` checks before a billed run: `bwrap` and `socat` for Claude Code's sandbox, `node` for Codex, and for both, PyYAML, a `TMPDIR` outside `/tmp`, `/var/tmp` and the repo, and `ast-grep` 0.39.5 on PATH. |
| Billed run | Benchmark | A run that calls a paid model. CI makes none. |
| Case | Cases | One behaviour eval of a skill, at `skills/<name>/tests/evals/<case>/`: `case.yaml`, `prompt.md` and `graders/`, and where it needs them, a scaffold, and an outcome check with a `baseline-prompt.md`. |
| Scaffold | Cases | The script `case.yaml` names, usually `place-files.sh`, that builds a case's fixture. |
| Fixture | Cases | The repo a run works in, built fresh for every run by the case's scaffold. With no scaffold, an empty directory. |
| Run | Cases | One session of the model on one case, in its own fixture. Every run is billed. |
| Follow rate | Follow rate | Whether a model, with a skill loaded, follows the skill's instructions, judged by the process: the tools a run calls, what they print, its reply and the files it writes. A run's rate is the share of its graders it passed, each weighted by its `weight` (1 by default). A case's is the mean of its runs'. A run with a grader that couldn't be judged is unable, and left out. |
| `follow_rate_evaluator.py` | Follow rate | Runs each case three times, with the skill and its hooks loaded, sends it `prompt.md`, and grades each run. |
| `prompt.md` | Follow rate | What a user of the skill types. For a user-invoked skill, `/<name> <arguments>`. |
| Grader | Follow rate | One checkable statement about a run, a file in the case's `graders/`. Its header says how it's checked, and its body says the same in a sentence. |
| Deterministic grader | Follow rate | A grader that gives the same verdict every time, with no model: `regex` (a JavaScript pattern over the trace, the last message or a file), `tool_used` (a tool called or not, its input matching a pattern), `tool_order` (one call before another), or `file_exists`. |
| `llm` grader | Follow rate | A grader a judge model decides, as a last resort: allowed only where the skill's `tests/evals/llm-graders.txt` lists it, with why no pattern can do the job. Its focus is the last message or a file, never the trace. |
| Judge | Follow rate | The model that votes on an `llm` grader: three votes, majority wins. Each vendor judges its own runs: `claude plugin eval`'s own judge for Claude Code, the judge model `eval_runner/pins.py` pins for Codex. |
| Complete rate | Complete rate | How good a model is at the task with no skill's instructions, judged by the outcome only, never by how the run got there. A case's rate is the share of its runs that reached the outcome. A run that couldn't be checked is unable, and left out. |
| `complete_rate_evaluator.py` | Complete rate | Runs each case that has an outcome check ten times, with no skill and no hook loaded, sends it `baseline-prompt.md`, and runs the outcome check on each run. It runs no grader. |
| `baseline-prompt.md` | Complete rate | The task, asked the way a user who never heard of the skill would ask it. It names no skill, slash command, `$` mention or skill script, and asks for what `prompt.md` implies: the requirement, what must stay, and where to leave the work. The user approves each one. |
| Outcome check | Complete rate | The case's `post-check.sh`, with a `baseline-prompt.md` beside it, run on a copy of the run's final tree. It checks what the task asked for by running the tree (a hidden test, the suite, files that must stay), never a step a skill takes. It prints `ok` or `FAIL` lines and exits 1 if any failed. The model never sees it: every `post-check*` file under `tests/` is kept out of every run. |
| Final tree | Complete rate | The files a run left in its fixture. The outcome check runs on a copy of them. |
| Last message | Complete rate | The model's final reply, for a task whose product is a reply, such as a review's verdict. The outcome check gets it in a file outside the tree's copy, at the path in `EVAL_LAST_MESSAGE`. With no last message, it gets none, and a check that reads one fails. |
| Reached, missed, unable | Complete rate | The outcome check's result for a run: reached when it exits 0, missed otherwise, and unable when the run left no tree to check or the check couldn't run. An unable run is an error, left out of the rate. |
| Reference fix | Complete rate | A solution the outcome check must pass: `post-check-fix.sh`, or `post-check-fix.md` for a reply. |
| `report.json` | Record | Each evaluator's report, in a directory under `TMPDIR`, outside the repo: each case's runs, their verdicts and rates, and their tokens and time, with the runs' evidence beside it. |
| `site/bench.db` | Record | The SQLite database of every benchmark run: the vendor, model, CLI version, judge, commit, tokens and duration, and a row per case and per grader. No transcripts, replies, prompts, or a grader's explanation or evidence. A benchmark run with an errored run, or a case short of its runs, is recorded and marked partial. Pushing it to `main` publishes it. |
| Dashboard | Record | `site/`, published to GitHub Pages at https://jackey8616.github.io/skills/. It reads `site/bench.db` in the browser and shows the complete rate first, then the follow rate. |
| A skill's `evals.test.sh` | Offline check | `skills/<name>/tests/evals.test.sh`. It runs no model, so CI runs it. It checks that every case loads and its fixture is what the case says, that each grader passes and fails what it should, and that each outcome check fails where the task isn't done and passes on its reference fix. The repo root's `evals.test.sh` is a different test, of the evaluators and `eval_runner/`. |
| `check-evals.py` | Offline check | skills-audit's check of a skill's cases, run by its `evals.test.sh`. It refuses a grader that can't give the same verdict every time (an `llm` grader not in `llm-graders.txt`, or one focused on the trace), one that cites a file only `collect.py` writes, and a pattern using syntax JavaScript lacks. |

## Open questions

- **A benchmark run's name:** what to call one benchmark run in `site/bench.db` and on the dashboard. "Run" already means one model session.
- **One evaluator or both:** whether `bench.py` always runs both evaluators, or can run one of them.
- **Claude Code without graders:** how `complete_rate_evaluator.py` runs Claude Code without grading. `claude plugin eval`, which runs Claude Code on a case, grades the case's graders. One way is a case copy with no graders, which is unverified. The other is running Claude Code another way, with its own sandbox.
- **Run counts:** whether the follow rate keeps three runs a case, and the complete rate ten.
