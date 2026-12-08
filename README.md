# skills

Agent skills for Claude Code and Codex.

## Install or upgrade

```bash
curl -fsSL https://raw.githubusercontent.com/jackey8616/skills/main/install.sh | bash
```

Copies every skill into `~/.claude/skills` and `~/.agents/skills`, and prints what it installed, upgraded, or removed. Re-run it to upgrade — nothing updates on its own. Start a new session afterwards.

Pin a version with `SKILLS_REF`:

```bash
curl -fsSL https://raw.githubusercontent.com/jackey8616/skills/main/install.sh | SKILLS_REF=<tag-or-commit> bash
```

Uninstall:

```bash
curl -fsSL https://raw.githubusercontent.com/jackey8616/skills/main/install.sh | bash -s -- --uninstall
```

The installer only touches skills it installed, with one exception: a symlink at a skill's path (a hand-linked dev checkout) is replaced with a copy. A real directory of the same name that it didn't create is skipped, never overwritten.

### Claude Code on the web

A cloud session runs in a fresh container, so the skills are installed per container, not once. Put the installer in your cloud environment's setup script: in the cloud environment menu in the session's title bar, choose Edit, then Setup script. It runs before Claude starts in every new session on that environment, whatever the repository:

```bash
curl -fsSL -H 'Accept: application/vnd.github.raw' \
  https://api.github.com/repos/jackey8616/skills/contents/install.sh | bash || true
```

It fetches the same `install.sh` through the GitHub API rather than `raw.githubusercontent.com`. With limited network access, the cloud proxy refuses `raw.githubusercontent.com`, while `api.github.com` and `codeload.github.com`, where the installer downloads from, get through. `|| true` is there because a failing setup script stops the session from starting. A failed install should cost you the skills, not the session. Pin a version as above, with `SKILLS_REF=<tag-or-commit>` before `bash`.

Each new container installs `main` as it is then. To upgrade a session that's already running, run the command in it and start a new session. See [cloud environments](https://code.claude.com/docs/en/cloud-environments) for the setup script and network access.

Test the installer (offline, throwaway `$HOME`):

```bash
bash install.test.sh
```

## Skills

How they fit together, in four diagrams: [docs/how-the-skills-fit.md](docs/how-the-skills-fit.md).

Model-invoked — the agent uses it when your request fits. You can also type the name.

| Skill | What it does |
| ----- | ------------ |
| [`test-first-code-review`](skills/test-first-code-review/SKILL.md) | Review a change, fix or feature, by running its tests first, then reading the code. Never touches the codebase. |
| [`review-loop`](skills/review-loop/SKILL.md) | Implement, have a fresh-context reviewer run `test-first-code-review`, fix what it finds, repeat until it passes; up to ten rounds. The requirement is locked first, from an issue, a PR, or a file you committed, so it can't be reworded along the way. The reviewer is a same-vendor subagent, or the other vendor in a Herdr tab when you ask for a cross-vendor review. A repo can list its own checks for the gate to run before each round. The verdict is recorded on disk, bound to the reviewed tree and the requirement, and you can re-check it with `verify.sh`; the final reply opens with `verify.sh --report`, the record printed by a script: every round, everything the gate let through, and what the record can't vouch for. Pairs with `/goal`. |
| [`cold-read`](skills/cold-read/SKILL.md) | Hand one document, a file or a GitHub issue, to a fresh reader with none of the conversation, and get back its list of what it would have to guess: terms never pinned down, decisions not made, criteria with no check, places that disagree, pointers that lead nowhere. It judges nothing and changes nothing. |
| [`mine-deviation`](skills/mine-deviation/SKILL.md) | When an agent notices it didn't follow a skill, it drafts an issue for the skill's maintainer and files it once you say yes. |

User-invoked — type the name to run it.

| Skill | What it does |
| ----- | ------------ |
| [`deepen`](skills/deepen/SKILL.md) | Rewrite a prompt into a deeper version of the task, not a bigger one. |
| [`distill-loop`](skills/distill-loop/SKILL.md) | Turn loose input, half a thought, a pasted note, a link, into one document, an issue or a file, from a template: a few rounds of questions with recommended defaults, up to ten, then a document checked against the template and read cold by `cold-read`. |
| [`setup-annotation-guard`](skills/setup-annotation-guard/SKILL.md) | Ban code comments in a repo with an ast-grep rule that allows only tool directives, wire it into lint and CI, and remove the comments already there. |

## Benchmark

![The benchmark: follow rate and complete rate](docs/benchmark.svg)

The skills' behaviour evals are run by hand as benchmark runs, every few days to a week, on a Claude Code model or a Codex model, and each benchmark run is recorded in [`site/bench.db`](site/bench.db), a SQLite database. A benchmark run measures one model two ways:

- **Complete rate**: how often the model reaches a task's outcome, with the skill and without it. Each case with an outcome check, a `post-check.sh` with a `baseline-prompt.md` beside it, runs on two sides, as many runs each. Without the skill, the model is sent the baseline prompt, the task as a user who never heard of the skill would ask it, with no skill or hook loaded and nothing installed on the machine within its reach. With the skill, it is sent the case's `prompt.md`, as a user of the skill types it, with the case's skills and their hooks loaded and nothing else. On both, the same outcome check runs on a copy of the run's final tree. Each run is reached, missed or unable, and the gap between the two sides is what the skill adds: each case's rate with the skill minus its rate without it, and over several cases the mean of those, over the cases both sides scored. [writing-cases.md](docs/writing-cases.md) has both files.
- **Follow rate**: how well the model follows a skill's instructions with the skill loaded. Every case runs with its skill and hooks, is sent its `prompt.md` and is graded by its graders. No outcome check runs.

The dashboard, **https://jackey8616.github.io/skills/**, reads the database in the browser. The database starts empty, and until a benchmark run is recorded the page says there is no data yet.

Record a benchmark run from the repo root, with a clean working tree:

```bash
TMPDIR=~/.eval-tmp python3 bench/bench.py --model <model-id>                  # Claude Code
TMPDIR=~/.eval-tmp python3 bench/bench.py --vendor codex --model <model-id>   # Codex
```

`bench.py` runs [`complete_rate_evaluator.py`](evaluator/complete_rate_evaluator.py) first, ten runs on each side of each case with an outcome check, twenty a case, then [`follow_rate_evaluator.py`](evaluator/follow_rate_evaluator.py), three runs for every case. Before either, it prints both billed counts and asks once, yes or no. It runs up to four cases, or for the complete rate up to four cases' sides, at once; `--concurrency <n>` (1 to 8) sets how many and is passed to both evaluators. They share your account's rate limit, so lower it if runs start failing on one. If the first evaluator fails as a whole or is interrupted, the second never starts. A benchmark run is recorded only when both finished and wrote their `report.json`; one with a run that errored, or a case, or a complete rate case's side, short of its runs or missing, is recorded and marked partial. `--only complete-rate` or `--only follow-rate` runs that evaluator alone and records nothing.

The judge of the follow rate's LLM graders follows the vendor: each vendor judges itself. A Claude Code run uses `claude plugin eval`'s own judge; a Codex run uses Codex, on the judge model [`evaluator/eval_runner/pins.py`](evaluator/eval_runner/pins.py) pins, through your `codex` sign-in.

A benchmark run records its vendor, model, CLI version, commit, judge, token counts (input, cached input and output, over every run) and duration. It also records a row per side of each case of the complete rate (its `arm`, `with` or `without` the skill, its runs, runs that reached the outcome, errors, token counts and duration), a row per case of the follow rate (its runs, passes, errors and score), and a row per grader (how many runs passed it, its type and config, the prose of its file at the commit, and an LLM judge's votes per run). A run an evaluator couldn't judge, `unable`, counts as an error. A case's score is the mean of its runs that were scored. Nothing else goes in the database: no transcripts, replies, prompts, grader explanations or evidence, nor the reason a run was unable, which can quote a run. Each evaluator's full report and evidence stay in a `bench-*` directory under `TMPDIR`, whose path it prints. Commit `site/bench.db` and push to `main` to publish it.

Prerequisites, checked before any billed run:

- The CLI at the version [`evaluator/eval_runner/pins.py`](evaluator/eval_runner/pins.py) pins: `claude` at `2.1.314 (Claude Code)` for a Claude Code run, signed in; `codex` at `codex-cli 0.166.0` for a Codex run, signed in (`codex login status`), which also judges its LLM graders. Any other version is refused, so a change in a CLI's evidence format can't silently change what a score means: moving to a new version means measuring it with the evaluators first, then moving the pin.
- For Claude Code, `bubblewrap` (`bwrap`) and `socat`: each run is sandboxed, and on Linux that needs both. For Codex, `node`, which grades its regex and tool graders.
- PyYAML, which the evaluators read the cases with.
- `TMPDIR` set to an existing directory outside `/tmp`, `/var/tmp` and the repo, since the sandbox denies writes under those.
- `ast-grep` 0.39.5 on PATH, for setup-annotation-guard's evals: with none, the skill installs it with npm, and the sandbox refuses the registry. `sg` doesn't count; on Linux that is the setgroups command. Install it pinned by hash into a venv outside `/tmp`, `/var/tmp` and the repo, and copy its `ast-grep` into a directory of its own on PATH. Copy, don't link: the sandbox shows a run the directories on PATH but not what a symlink there points to. And not the venv's `bin/` on PATH, whose `python3` has no PyYAML and would shadow yours:

  ```bash
  python3 -m venv ~/.ast-grep
  ~/.ast-grep/bin/pip install --require-hashes -r skills/setup-annotation-guard/tests/requirements.txt
  mkdir -p ~/.ast-grep/path && cp ~/.ast-grep/bin/ast-grep ~/.ast-grep/path/
  export PATH=~/.ast-grep/path:$PATH
  ```

- A clean working tree, so the commit it records is the one that ran. `site/bench.db` itself doesn't count.

`bash bench.test.sh` tests `bench.py` offline, with fake evaluators, `claude` and `codex`.

The dashboard is `site/`, plain HTML and JS with [sql.js](https://sql.js.org) from a CDN, pinned by version and SRI hash; there is no build step. To view it locally: `cd site && python3 -m http.server`, then open http://localhost:8000. `.github/workflows/pages.yml` publishes `site/` to GitHub Pages on each push to `main` that changes it. Enable Pages once: in the repo's Settings → Pages, set Source to "GitHub Actions".

## Evaluate existing behaviour cases

The two evaluators and their `eval_runner` package live in [`evaluator/`](evaluator/), with their offline tests. Each runs on its own, from the repo root, on Claude Code or Codex, over the cases already in `skills/*/tests/evals/`; there is no second suite:

```bash
python3 evaluator/follow_rate_evaluator.py [selection] --vendor claude|codex [--output <new-directory-under-TMPDIR>]
python3 evaluator/complete_rate_evaluator.py [selection] --vendor claude|codex [--output <new-directory-under-TMPDIR>]
```

### Prerequisites

- Python 3.10+, Node.js (graders' patterns run as JavaScript regexes), git and bash.
- PyYAML from the repo's hash-pinned requirements, preferably in a virtual environment outside `/tmp`, `/var/tmp` and the repo:

  ```bash
  python3 -m venv ~/.skills-eval-venv
  . ~/.skills-eval-venv/bin/activate
  pip install --require-hashes -r requirements.txt
  ```

- On macOS, GNU tools first on PATH, for both the offline checks and the runs: Homebrew `gnu-sed`, and `coreutils`' `libexec/gnubin` for `paste`. Some fixtures and distill-loop's checks assume them.
- For billed runs, the same as a benchmark run's, above: the pinned CLI, signed in; `bubblewrap` and `socat` for Claude Code; `ast-grep` 0.39.5 on PATH; and `TMPDIR` set to an existing directory outside `/tmp`, `/var/tmp` and the repo. A Codex `codex` must be installed outside `$TMPDIR` and `/tmp`, or its runs without the skill are unable.

### Offline checks

No model runs; CI runs both:

```bash
bash evaluator/evals.test.sh
python3 lint-skills.py
```

List the cases and their runs without calling a model. A catalog writes nothing, needs no `TMPDIR`, exits 0, and prints its report as JSON on its last line:

```bash
python3 evaluator/follow_rate_evaluator.py --vendor codex --catalog
python3 evaluator/complete_rate_evaluator.py --catalog
```

The follow rate's catalog lists every case, the complete rate's only the cases with an outcome check, each on both its sides.

### Billed runs

These call paid models. Start with one small case on each vendor:

```bash
export TMPDIR=~/.eval-tmp
python3 evaluator/follow_rate_evaluator.py skills/deepen/tests/evals/empty-arguments-asks \
  --vendor claude --runs 1 --output skill-eval-claude-example
python3 evaluator/follow_rate_evaluator.py skills/deepen/tests/evals/empty-arguments-asks \
  --vendor codex --runs 1 --output skill-eval-codex-example
python3 evaluator/complete_rate_evaluator.py skills/review-loop/tests/evals/red-check-gets-fixed \
  --vendor claude --runs 1 --output skill-eval-complete-example
```

Then every case:

```bash
python3 evaluator/follow_rate_evaluator.py skills --vendor claude --output skill-eval-claude-all
python3 evaluator/follow_rate_evaluator.py skills --vendor codex --concurrency 4 --output skill-eval-codex-all
python3 evaluator/complete_rate_evaluator.py skills --vendor codex --output skill-eval-codex-complete
```

On a model of your choice, through Codex's app-server, say:

```bash
python3 evaluator/follow_rate_evaluator.py skills/cold-read/tests/evals/finds-planted-gaps \
  --vendor codex --model gpt-6.2-sol --output skill-eval-app-server
```

- **Selection**: a case, a skill's eval directory, a skill directory, or `skills/` (the default).
- **`--output`**: a new directory, as a relative path under `$TMPDIR`, nested ones included; `output/<UTC timestamp>` when left out. An absolute path, one climbing out with `..`, one that exists, and a `TMPDIR` that is unset or inside the repo are refused before anything is written. The evaluator prints the report's path when it ends.
- **`--runs N`** (1 to 50): runs of each selected case; three for the follow rate, ten on each side for the complete rate.
- **`--model MODEL`**: the execution model only; it never changes the judge, which follows the vendor as in a benchmark run.
- **`--concurrency N`** (`-j`, 1 to 8, default 1): cases run at once, each in its own directory, or for the complete rate cases' sides. Runs at once share the rate limit; keep a Codex run at 4 or lower. Ctrl-C stops every running child: running cases are recorded interrupted and the rest pending.

Each output holds `report.json`, a before-and-after SHA-256 manifest of the cases' source files, which must match, and a directory per case with its runs' evidence. The follow rate's reports keep source identities, judgments, raw execution evidence, scores and coverage. Codex runs through its app-server, which records Skill and Agent calls and the selected Stop hook. Judgments it can't make stay unable. The complete rate's reports keep each run's outcome, on each side of a case. Claude Code runs directly there, on both sides, with its sandbox on, only the case's own allowed tools and Bash, Write, Edit and Agent, with the skill Skill too, and no settings, skills, plugins (its built-in ones turned off) or MCP servers but the run's own, with the skill the case's skills and their hooks; a run whose own start lists more is unable. Codex's side without the skill is denied every place a copy of a skill is known to lie: all of `$TMPDIR` and `/tmp`, the user's installed skills and the case's skills in the checkout, and is unable if Codex itself lists one of the case's skills. Each run records its token counts and duration. Only the pinned CLI versions run.

Exit status: 0 when every run passed (follow rate) or reached the outcome on both sides (complete rate); 1 when one failed or missed; 2 when a run couldn't be judged or checked, or the cases changed while it ran; 130 when interrupted.
