Agent skills, written from scratch. Markdown, plus a few scripts and their tests.

## Tests

Tests are offline. Run the one for whatever you changed, and `python3 lint-skills.py` for any change under `skills/`. CI (`.github/workflows/test.yml`) runs the lint and every test on each pull request and each push to `main`. Most need PyYAML (`pip install --require-hashes -r requirements.txt`); the evals tests need `node`; setup-annotation-guard's need ast-grep 0.39.5 (`pip install --require-hashes -r skills/setup-annotation-guard/tests/requirements.txt`, or `AST_GREP=<path>`); sketch-diagram's glyphs test needs fontTools (`pip install --require-hashes -r skills/sketch-diagram/requirements.txt`).

Each skill's own tests are listed in its `skills/<name>/tests/README.md`, beside its layout: read it before changing the skill, and list a new test there; a suite's in its `suites/<name>/tests/README.md`. The rest are here:

- `bash evaluator/evals.test.sh` — `evaluator/`: both evaluators and their `eval_runner` package, their flags, adapters, isolation and reports, with stand-in `claude` and `codex`
- `bash install.test.sh` — `install.sh`, and that it installs no outcome check or hidden test
- `bash plugin.test.sh` — `plugin/`, `.claude-plugin/` and `build-plugin.sh`: that the plugin and its marketplace entry agree, no version is pinned, `plugin/skills/` is an up-to-date copy of `skills/` with no tests, link or second `plugin.json`, claude.ai's limits hold, README gives the install, and what a build copies and `--check` refuses
- `bash bench.test.sh` — `bench/bench.py` with fake evaluators and CLIs: its refusals, question, runs and database; skills content hashes and the independent offline `bench/migrate.py`, including historical backfill and unavailable sources; `site/`'s sql.js pins and `node site/app.test.js`
- `bash check-evals.test.sh` — `check-evals.py`, the case check each skill's and each suite's `evals.test.sh` runs, on a made-up skill and suite and copies of them each check breaks
- `bash lint-skills.test.sh` — `lint-skills.py`, one fixture per rule its docstring lists, and its `--list-tests`, the list CI runs

## Layout

One skill per directory: `skills/<name>/SKILL.md`, with `skills/<name>/agents/openai.yaml` beside it for Codex. The yaml is never optional. A skill's tests go in `skills/<name>/tests/`; `install.sh` leaves that directory out. A suite's go in `suites/<name>/tests/`. Every other `*.test.sh` sits at the repo root or in `evaluator/`. A skill's or a suite's tests are listed in its `tests/README.md`, every other test above; `lint-skills.py` checks both, and `python3 lint-skills.py --list-tests` prints every test in a place it accepts, the list CI runs, with no glob of its own.

A skill's behaviour evals go in `skills/<name>/tests/evals/`, one folder per case, in the layout `claude plugin eval` reads; a case that needs a repo builds it with a `place-files.sh` scaffold. Each skill with evals has a `tests/evals.test.sh` that runs no model and checks every case loads and every fixture is what its case says. Every grader gives the same verdict every time: `regex`, `tool_used`, `tool_order` or `file_exists`, and an `llm` grader only when its skill's `tests/evals/llm-graders.txt` lists it with why. `docs/writing-cases.md` says how; `check-evals.py` refuses the rest.

A skill that hands work to another loads both in its cases: `plugins:` in `case.yaml` lists the skill and the other. A case that needs a hook ships it as a test-only plugin in the case's own folder (`.claude-plugin/plugin.json` and `hooks/hooks.json`), listed under `plugins:` too, since eval runs read no project settings.

A suite is a set of skills measured together: `suites/<name>/tests/evals/<case>/`, beside `skills/`, not inside any one skill, and never installed. Its cases are the suite's own; the skills are only referred to. A suite case is an outcome case, in the complete rate alone: `case.yaml` with `plugins:` listing two or more skills as `../../../../../skills/<name>`, `prompt.md` with turn 1, `turns/02-few-words.md`, `turns/03-few-words.md` and on for the later turns, sent in that order to one session, `baseline-prompt.md`, the without-skill side's one turn, holding everything the skills' turns tell the model, and `post-check.sh`. It may list a test-only plugin in its own folder holding only `.claude-plugin/plugin.json` and `hooks/`; it has no graders. A suite's name is never a skill's. Each suite has a `tests/evals.test.sh` that runs `check-evals.py suites/<name>`, as each skill's runs `check-evals.py` on it. Run a suite's cases by hand with `TMPDIR=~/.eval-tmp python3 evaluator/complete_rate_evaluator.py suites/<name>`; `docs/writing-cases.md` says how to write one.

`evaluator/tests/fixtures/` is a test fixture for the evaluator's tests: a made-up repo with stand-in skills and a stand-in suite, no real skill or suite. Don't copy it, reference it or install it. Real cases go in `skills/<name>/tests/evals/` and `suites/<name>/tests/evals/`.

The evals are billed model runs, so they stay out of CI. Run them by hand from the repo root, with `TMPDIR` an existing directory outside `/tmp`, `/var/tmp` and the repo, and on Linux `bubblewrap` and `socat` installed; a case listing other skills runs from `skills/`:

```bash
TMPDIR=~/.eval-tmp claude plugin eval skills/<name> --eval-dir tests/evals --scaffold --allow-tools Bash Write Edit --runs 1
TMPDIR=~/.eval-tmp claude plugin eval skills --eval-dir <name>/tests/evals --scaffold --allow-tools Bash Write Edit --runs 1
```

setup-annotation-guard's cases need ast-grep 0.39.5 on PATH first; README's Benchmark section says how. The cases' `place-files.sh` write the placeholder files the sandbox leaves in a run's directory to `.git/info/exclude`; if those names change, update the list in all four.

The eval runner is `evaluator/`: `follow_rate_evaluator.py`, `complete_rate_evaluator.py`, the `eval_runner` package and its tests. `bench/bench.py --model <id>` records a benchmark run in `site/bench.db`, which `site/` shows; README's "Benchmark" and "Evaluate existing behaviour cases" sections have the steps, and [docs/benchmark.svg](docs/benchmark.svg) the diagram.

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

The repo is also a marketplace, `.claude-plugin/marketplace.json`, with one plugin, `plugin/`. Its `plugin/skills/` is a committed copy of `skills/` without the tests: never edit it. After any change under `skills/` outside a `tests/`, run `bash build-plugin.sh` and commit what it writes in the same change; `plugin.test.sh` fails until then. The copy is there because claude.ai refused the plugin when it was the whole repo ("1 plugin failed validation", no reason given). Leave `version` out of both: a pinned one keeps every install on its old copy until it's raised, and without one each commit on `main` is a new version. Never rename the plugin: its name is the skills' prefix and the install id. After changing either file, run `claude plugin validate .` and `claude plugin validate plugin` too; each should end `Validation passed with warnings`. Expect the warning that no version is set, and, on `plugin`, the plugin directory checks, a missing license and icon: those are for submitting to Anthropic's directory, which this repo hasn't done.

## Gotchas

`AGENTS.md` symlinks to this file. Edit here, both harnesses follow.
