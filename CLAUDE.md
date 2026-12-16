Agent skills, written from scratch. Markdown, plus a few scripts and their tests.

## Tests

Tests are offline. Run the one for whatever you changed, and `python3 lint-skills.py` for any change under `skills/`. CI (`.github/workflows/test.yml`) runs the lint and every test on each pull request and each push to `main`. Most need PyYAML (`pip install --require-hashes -r requirements.txt`); the evals tests need `node`; setup-annotation-guard's need ast-grep 0.39.5 (`pip install --require-hashes -r skills/setup-annotation-guard/tests/requirements.txt`, or `AST_GREP=<path>`).

Each skill's own tests are listed in its `skills/<name>/tests/README.md`, beside its layout: read it before changing the skill, and list a new test there. The rest are here:

- `bash evaluator/evals.test.sh` — `evaluator/`: both evaluators and their `eval_runner` package, their flags, adapters, isolation and reports, with stand-in `claude` and `codex`; the cases a skill's `complete-rate-retired.txt` retires; and `calibrate.py`, a calibration batch named before it runs and a report judged against it
- `bash install.test.sh` — `install.sh`, and that it installs no outcome check or hidden test
- `bash bench.test.sh` — `bench/bench.py` with fake evaluators and CLIs: its refusals, question, runs and database, a retired case left out of the complete rate; skills content hashes and the independent offline `bench/migrate.py`, including historical backfill and unavailable sources; `site/`'s sql.js pins and `node site/app.test.js`
- `bash check-evals.test.sh` — `check-evals.py`, the case check each skill's `evals.test.sh` runs, on a made-up skill and copies of it each check breaks
- `bash lint-skills.test.sh` — `lint-skills.py`, one fixture per rule its docstring lists

## Layout

One skill per directory: `skills/<name>/SKILL.md`, with `skills/<name>/agents/openai.yaml` beside it for Codex. The yaml is never optional. A skill's tests go in `skills/<name>/tests/`; `install.sh` leaves that directory out. Every other `*.test.sh` sits at the repo root or in `evaluator/`. A skill's tests are listed in its `tests/README.md`, every other test above; `lint-skills.py` checks both.

A skill's behaviour evals go in `skills/<name>/tests/evals/`, one folder per case, in the layout `claude plugin eval` reads; a case that needs a repo builds it with a `place-files.sh` scaffold. Each skill with evals has a `tests/evals.test.sh` that runs no model and checks every case loads and every fixture is what its case says. Every grader gives the same verdict every time: `regex`, `tool_used`, `tool_order` or `file_exists`, and an `llm` grader only when its skill's `tests/evals/llm-graders.txt` lists it with why. `docs/writing-cases.md` says how; `check-evals.py` refuses the rest.

A skill that hands work to another loads both in its cases: `plugins:` in `case.yaml` lists the skill and the other. A case that needs a hook ships it as a test-only plugin in the case's own folder (`.claude-plugin/plugin.json` and `hooks/hooks.json`), listed under `plugins:` too, since eval runs read no project settings.

The evals are billed model runs, so they stay out of CI. Run them by hand from the repo root, with `TMPDIR` an existing directory outside `/tmp`, `/var/tmp` and the repo, and on Linux `bubblewrap` and `socat` installed; a case listing other skills runs from `skills/`:

```bash
TMPDIR=~/.eval-tmp claude plugin eval skills/<name> --eval-dir tests/evals --scaffold --allow-tools Bash Write Edit --runs 1
TMPDIR=~/.eval-tmp claude plugin eval skills --eval-dir <name>/tests/evals --scaffold --allow-tools Bash Write Edit --runs 1
```

setup-annotation-guard's cases need ast-grep 0.39.5 on PATH first; README's Benchmark section says how. The cases' `place-files.sh` write the placeholder files the sandbox leaves in a run's directory to `.git/info/exclude`; if those names change, update the list in all four.

The eval runner is `evaluator/`: `follow_rate_evaluator.py`, `complete_rate_evaluator.py`, the `eval_runner` package and its tests, and `calibrate.py`, for a batch that calibrates the complete rate's cases ([docs/complete-rate-calibration.md](docs/complete-rate-calibration.md)). `bench/bench.py --model <id>` records a benchmark run in `site/bench.db`, which `site/` shows; README's "Benchmark" and "Evaluate existing behaviour cases" sections have the steps, and [docs/benchmark.svg](docs/benchmark.svg) the diagram.

## Invocation

Every skill is user-invoked or model-invoked. Set it in both harnesses or neither.

|               | `SKILL.md` frontmatter           | `agents/openai.yaml`                      |
| ------------- | -------------------------------- | ----------------------------------------- |
| User-invoked  | `disable-model-invocation: true` | `policy.allow_implicit_invocation: false` |
| Model-invoked | omit it                          | omit the `policy` block                   |

The description follows the choice. User-invoked: one human-facing line, no triggers. Model-invoked: keep trigger phrasing ("Use when the user…") so auto-invocation fires.

`agents/openai.yaml` shape:

```yaml
interface:
  display_name: "Name"
  short_description: "One line for the Codex picker"
# policy:                            # user-invoked only
#   allow_implicit_invocation: false
```

## Add, rename, remove a skill

Update the skill table in `README.md` in the same change.

## Install

`install.sh` downloads a tarball of `main` and copies skills in — no clone, no symlinks. Upgrades are explicit: the user re-runs it. Don't add auto-update.

Installed skills are copies of `main`, not of your checkout. To try a skill from a branch, run the installer with `SKILLS_REF=<branch>`, or symlink the skill dir by hand — the next install replaces that symlink.

To hand-test a branch's skills in an ordinary session, in a fixture repo, without touching what's installed, link each skill the run uses into the fixture as a project skill. Installed copies of the same name win over project ones, so keep them out of the session:

- **Claude Code** loads `~/.claude/skills/<name>` over `.claude/skills/<name>`. Start it with `--setting-sources project,local`, which skips user settings, personal skills among them:

  ```bash
  mkdir -p <fixture>/.claude/skills
  ln -s "$PWD/skills/review-loop" "$PWD/skills/test-first-code-review" <fixture>/.claude/skills/
  cd <fixture> && claude --setting-sources project,local
  ```

  `Base directory for this skill:` in the transcript says which copy loaded. `--plugin-dir` doesn't do instead: it namespaces the skills (`<dir>:<name>`), so a skill that calls another by name still gets the installed one.
- **Codex** lists both `.agents/skills/<name>` and `~/.agents/skills/<name>`, and a `$<name>` mention doesn't pick one. Move each installed copy out of `~/.agents/skills/` for the run, then put it back: `mv ~/.agents/skills/<name> ~/.agents/<name>.aside`, and afterwards `mv ~/.agents/<name>.aside ~/.agents/skills/<name>`.

`claude plugin eval` needs none of this: each run gets its own home, with only the skill under test and the skills its cases list under `plugins:`.

## Gotchas

`AGENTS.md` symlinks to this file. Edit here, both harnesses follow.
