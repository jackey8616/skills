# skills

Agent skills for Claude Code and Codex.

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/jackey8616/skills/main/install.sh | bash
```

- Copies every skill into `~/.claude/skills` and `~/.agents/skills`, and prints what it installed, upgraded or removed.
- Upgrade: run it again. Nothing updates on its own.
- Start a new session afterwards.

Other ways to run it:

```bash
# Pin a version
curl -fsSL https://raw.githubusercontent.com/jackey8616/skills/main/install.sh | SKILLS_REF=<tag-or-commit> bash

# Uninstall
curl -fsSL https://raw.githubusercontent.com/jackey8616/skills/main/install.sh | bash -s -- --uninstall
```

<details>
<summary>What the installer touches</summary>

It only touches skills it installed, with one exception: a symlink at a skill's path (a hand-linked dev checkout) is replaced with a copy. A real directory of the same name that it didn't create is skipped, never overwritten.

Test the installer (offline, throwaway `$HOME`): `bash install.test.sh`

</details>

### As a plugin

The repo is also a marketplace with one Claude Code plugin, `clode-skills`: `plugin/`, a copy of the skills without their tests. Use this or `install.sh` on a machine, not both: with both, every skill is there twice.

- **Your claude.ai account**: [Customize → Plugins](https://claude.ai/customize/plugins) → Add → Add marketplace → `jackey8616/skills`, then add `clode-skills`. It loads wherever you use that account: chat, Cowork, Claude Code and its cloud sessions, and Claude Duet, with nothing to set up there.
- **One machine, from the shell**:

  ```bash
  claude plugin marketplace add jackey8616/skills
  claude plugin install clode-skills@jackey8616
  ```

<details>
<summary>What differs from <code>install.sh</code></summary>

- Names carry a prefix: `/clode-skills:review-loop`, not `/review-loop`.
- Claude only. Codex needs `install.sh`.
- Updates: every commit on `main` is a new version. On claude.ai, the marketplace's "Check for updates" pulls it, or turn on "Sync automatically"; in the shell, `claude plugin marketplace update jackey8616`, then `claude plugin update clode-skills@jackey8616`.
- The user-invoked skills need their name typed with the slash, as `/clode-skills:distill-loop`. Asked for in plain words, Claude can't start them.

</details>

### Claude Code on the web

Skip this if your claude.ai account has the plugin: cloud sessions load it already, and with both, every skill is there twice.

Otherwise, put this in your cloud environment's setup script (session title bar → cloud environment menu → Edit → Setup script):

```bash
curl -fsSL -H 'Accept: application/vnd.github.raw' \
  https://api.github.com/repos/jackey8616/skills/contents/install.sh | bash || true
```

<details>
<summary>Why this command</summary>

- A cloud session runs in a fresh container, so the skills install per container. The setup script runs before Claude starts in every new session on that environment, whatever the repository.
- It fetches `install.sh` through the GitHub API: with limited network access the cloud proxy refuses `raw.githubusercontent.com`, while `api.github.com` and `codeload.github.com`, where the installer downloads from, get through.
- `|| true`: a failing setup script stops the session from starting. A failed install should cost you the skills, not the session.
- Pin a version with `SKILLS_REF=<tag-or-commit>` before `bash`.
- Each new container installs `main` as it is then. To upgrade a running session, run the command in it and start a new session.
- See [cloud environments](https://code.claude.com/docs/en/cloud-environments) for the setup script and network access.

</details>

## Skills

How they fit together, in four diagrams: [docs/how-the-skills-fit.md](docs/how-the-skills-fit.md).

**Model-invoked:** the agent uses it when your request fits. You can also type the name.

| Skill | What it does |
| ----- | ------------ |
| [`test-first-code-review`](skills/test-first-code-review/SKILL.md) | Reviews a change by running its tests first, then reading the code. Never edits. |
| [`review-loop`](skills/review-loop/SKILL.md) | Repeats review → fix until a fresh reviewer passes it; the verdict is recorded on disk and `verify.sh` re-checks it. Pairs with `/goal`. |
| [`cold-read`](skills/cold-read/SKILL.md) | A fresh reader lists what a document leaves it to guess. |
| [`mine-deviation`](skills/mine-deviation/SKILL.md) | When an agent didn't follow a skill, drafts an issue for its maintainer. |

**User-invoked:** type the name to run it.

| Skill | What it does |
| ----- | ------------ |
| [`deepen`](skills/deepen/SKILL.md) | Rewrites a prompt into a deeper task, not a bigger one. |
| [`distill-loop`](skills/distill-loop/SKILL.md) | Turns loose input into one document, through a few rounds of questions. |
| [`setup-annotation-guard`](skills/setup-annotation-guard/SKILL.md) | Bans code comments with an ast-grep rule, and removes the ones already there. |
| [`sketch-diagram`](skills/sketch-diagram/SKILL.md) | Draws a hand-drawn SVG diagram of how something really works, checked by script and by eye before it's handed over. |

Each skill's `SKILL.md` has the details.

## Benchmark

![The benchmark: follow rate and complete rate](docs/benchmark.svg)

A benchmark run measures one model two ways:

- **Complete rate**: does the model finish the task, with the skill and without it? The gap is what the skill adds.
- **Follow rate**: with the skill loaded, does the model follow its instructions?

Results: **https://jackey8616.github.io/skills/**, read from [`site/bench.db`](site/bench.db).

<details>
<summary>Skills versions and database migration</summary>

The dashboard groups runs by the content of the entire tracked `skills/` tree, including
its tests, prompts, graders, executable flags and symlink targets. The skills hash is
the Git tree object ID at `<source commit>:skills`: identical trees across commits
share a version. Changes outside `skills/`, such as this README, the website or shared
evaluators, do not change it. Labels use `sk-<hash>` with a shortened hash and a full
value available to inspect. Storage and grouping use the full hash. Every execution
keeps its own ID, scores and source commit; the runs table and grader links preserve
that provenance. Within a skills version, each vendor/model shows its highest-ID
complete run, or its highest-ID partial run if no complete run exists.

Upgrade an existing database separately, without running or paying for evaluations:

```bash
python3 bench/migrate.py                       # site/bench.db
python3 bench/migrate.py --db /path/to/bench.db  # a custom database
```

Migration adds `skills_hash` and backfills missing values using local Git trees only;
it never fetches history or changes existing scores. It also adds `concurrency`, the
most runs each evaluator had alive at once, after it; a past run's stays empty, as
nothing recorded it, and the dashboard shows none for it. Runs whose sources are unavailable
stay in separate legacy commit groups. It is safe to repeat the operation, including
after making missing history available locally. New databases already use this schema.
The benchmark recorder refuses an old schema before any billed work and names the
migration command; it does not migrate automatically. The dashboard can also display
an unmigrated database using its legacy commit groups.

Migration also adds `control` to each complete rate row: 1 for a control, a case whose
`post-check.sh` says `# a control case:` ([docs/writing-cases.md](docs/writing-cases.md)),
0 for any other. It reads each row's case from its run's own skills tree, by
`skills_hash`, in the local Git objects, so a run keeps its controls marked whatever
later commits do to its cases; a row whose run has no skills hash, or whose tree isn't
in the clone, stays empty until a later migration finds the tree. `bench.py` marks the
rows it records the same way, from the tree it ran. A row with no mark is not a control.

The dashboard keeps a skill's controls out of its gap, its All cases row, its summary
line and its card's complete rate points: a control's right outcome needs no skill, so
both sides reach it, and averaging it in would about halve the gap. It shows them apart:
a Controls row right after All cases, each side's rate over the controls pooled and its
false alarms, the runs that missed a control of those that didn't error, with no gap;
and after the other cases, each control's own row, marked `control`. A skills version
whose outcome cases are all controls shows its All cases row and summary line as not
measured. The follow rate counts controls as any case.

</details>

Record a run from the repo root, with a clean working tree:

```bash
TMPDIR=~/.eval-tmp python3 bench/bench.py --model <model-id>                  # Claude Code
TMPDIR=~/.eval-tmp python3 bench/bench.py --vendor codex --model gpt-6.3-astra   # Codex, GPT-6.3 Astra
```

It prints how many billed runs it will make and asks once. Then commit `site/bench.db` and push to `main` to publish it.

<details>
<summary>Prerequisites (checked before any billed run)</summary>

- The CLI at the version [`evaluator/eval_runner/pins.py`](evaluator/eval_runner/pins.py) pins, signed in:
  - Claude Code: `claude` at `2.1.314 (Claude Code)`.
  - Codex: `codex` at `codex-cli 0.177.1` (`codex login status`). It also judges its LLM graders.
  - Install the qualified Codex release with `npm install -g @openai/codex@0.177.1`, then confirm `codex --version` and `codex login status`.
  - Any other version is refused. To move to a new version, measure it with the evaluators first, then move the pin.
- Claude Code: `bubblewrap` (`bwrap`) and `socat`, for its sandbox on Linux. Codex: `node`, which grades its regex and tool graders.
- PyYAML.
- `TMPDIR` set to an existing directory outside `/tmp`, `/var/tmp` and the repo; the sandbox denies writes under those.
- A clean working tree, so the commit it records is the one that ran. `site/bench.db` doesn't count.
- `ast-grep` 0.39.5 on PATH, for setup-annotation-guard's evals. Install it like this:

  ```bash
  python3 -m venv ~/.ast-grep
  ~/.ast-grep/bin/pip install --require-hashes -r skills/setup-annotation-guard/tests/requirements.txt
  mkdir -p ~/.ast-grep/path && cp ~/.ast-grep/bin/ast-grep ~/.ast-grep/path/
  export PATH=~/.ast-grep/path:$PATH
  ```

  - Without it, the skill installs it with npm, and the sandbox refuses the registry.
  - `sg` doesn't count: on Linux that is the setgroups command.
  - Copy, don't link: the sandbox shows a run the directories on PATH, not what a symlink there points to.
  - Don't put the venv's `bin/` on PATH: its `python3` has no PyYAML and would shadow yours.

</details>

<details>
<summary>How a run works</summary>

- `bench.py` runs [`complete_rate_evaluator.py`](evaluator/complete_rate_evaluator.py) first: ten runs on each side of each case with an outcome check, a skill's or a suite's, twenty a case. Then [`follow_rate_evaluator.py`](evaluator/follow_rate_evaluator.py): three runs for every skill's case. It runs both on `.`, the repo root, and names each skill and each suite with its case count before it asks.
- Up to four runs are alive at once, from one case or several: each run of a case, or of a complete rate side, takes one slot. `--concurrency <n>` (1 to 8) changes that for both evaluators, and the benchmark run records it. They share your account's rate limit, so lower it if runs start failing.
- If the first evaluator fails as a whole or is interrupted, the second never starts.
- A run is recorded only when both evaluators finished and wrote their `report.json`. One with an errored run, or a case or side short of its runs, is recorded and marked partial: `partial` for a skill's case, `suites_partial` for a suite's, so a suite's shortfall never marks the skill report partial.
- `--only complete-rate` or `--only follow-rate` runs one evaluator and records nothing.
- The follow rate's LLM graders are judged by the same vendor: `claude plugin eval`'s own judge for Claude Code; for Codex, the judge model `pins.py` pins, through your `codex` sign-in.

**Complete rate, in detail.** Each case with an outcome check (a `post-check.sh` with a `baseline-prompt.md` beside it) runs on two sides, as many runs each:

- Without the skill: sent the baseline prompt, the task as a user who never heard of the skill would ask it. No skill or hook loaded, and nothing installed on the machine within reach.
- With the skill: sent the case's `prompt.md`, as a user of the skill types it, with the case's skills and their hooks loaded and nothing else.
- On both, the same outcome check runs on a copy of the run's final tree: reached, missed or unable.
- The gap: each case's rate with the skill minus its rate without it; over several cases, the mean of those, over the cases both sides scored.
- [writing-cases.md](docs/writing-cases.md) has both files.

**Suites, in detail.** A suite is a set of skills measured together, used one after another as a user would, such as `deepen`, then `distill-loop` with `cold-read`, then the implementation. Its cases sit in `suites/<name>/tests/evals/<case>/`, beside `skills/`, and run in the complete rate alone:

- With the skills: every skill the case's `plugins:` lists, loaded together, sent `prompt.md`'s turn, then each of its `turns/02-….md`, `turns/03-….md` and on, in order, to one session: on Claude Code, turn 1 a `claude -p` process and each later turn a `claude -p --resume <session>`; on Codex, a further `turn/start` on the same thread, a `/<skill>` turn sent as `$<skill>`. `timeout_seconds` is the budget of every turn together. A turn that would make a single-turn run unable makes the run unable; one that ends at `max_turns` or cut off ends the run, and the outcome check runs on the tree as it stands.
- Without any skill: `baseline-prompt.md`, one turn, as a skill's case's.
- The follow rate selects no suite case: its `--catalog` lists each as not run, with why.
- Run one suite by hand: `python3 evaluator/complete_rate_evaluator.py suites/<name>`.
- The dashboard shows suites in an area of their own, apart from every skill's report: a set's result stands for no skill in it.

**Follow rate, in detail.** Every skill's case runs with its skill and hooks, is sent its `prompt.md`, and is graded by its graders. No outcome check runs.

</details>

<details>
<summary>What the database records</summary>

- Each benchmark run: vendor, model, CLI version, source commit, skills hash, judge, token counts (input, cached input, output, over every run), duration and `concurrency`, the `--concurrency` it ran with (empty for a run recorded before it was), and `suites_hash`, the tree ID of `suites/` (empty at a commit with none), with `suites_partial` beside `partial`.
- A row per side of each complete rate case: its `arm` (`with` or `without` the skill), runs, runs that reached the outcome, errors, tokens and duration, and `suite`, the suite's name for a suite case's row (its `skill` holds the name too), empty for a skill's.
- A row per follow rate case: runs, passes, errors and score. A case's score is the mean of its scored runs.
- A row per grader: runs that passed it, its type and config, its file's prose at the commit, and an LLM judge's votes per run.
- A run an evaluator couldn't judge, `unable`, counts as an error.
- Nothing else: no transcripts, replies, prompts, grader explanations or evidence, nor why a run was unable, which can quote a run. Each evaluator's full report stays in a `bench-*` directory under `TMPDIR`, whose path it prints.

</details>

<details>
<summary>The dashboard and its tests</summary>

- `bash bench.test.sh` tests `bench.py` offline, with fake evaluators, `claude` and `codex`.
- The dashboard is `site/`: plain HTML and JS, with [sql.js](https://sql.js.org) from a CDN pinned by version and SRI hash. No build step.
- View it locally: `cd site && python3 -m http.server`, then open http://localhost:8000.
- `.github/workflows/pages.yml` publishes `site/` to GitHub Pages on each push to `main` that changes it. Enable Pages once: Settings → Pages → Source: "GitHub Actions".

</details>

## Evaluate existing behaviour cases

Each evaluator runs on its own, over the cases its selection holds: by default `.`, the repo root, every skill's case in `skills/*/tests/evals/` and every suite's in `suites/*/tests/evals/`, in one report; `skills` for the skills' alone, `suites/<name>` for one suite's. A selection is resolved against the repo, whatever the working directory. They live in [`evaluator/`](evaluator/), with their `eval_runner` package and offline tests.

```bash
python3 evaluator/follow_rate_evaluator.py [selection] --vendor claude|codex [--output <new-directory-under-TMPDIR>]
python3 evaluator/complete_rate_evaluator.py [selection] --vendor claude|codex [--output <new-directory-under-TMPDIR>]
```

### 1. Set up

- Python 3.10+, Node.js (graders' patterns run as JavaScript regexes), git and bash.
- PyYAML, from the repo's hash-pinned requirements, preferably in a venv outside `/tmp`, `/var/tmp` and the repo:

  ```bash
  python3 -m venv ~/.skills-eval-venv
  . ~/.skills-eval-venv/bin/activate
  pip install --require-hashes -r requirements.txt
  ```

- macOS: put GNU tools first on PATH, for the offline checks and the runs: Homebrew `gnu-sed`, and `coreutils`' `libexec/gnubin` for `paste`.
- For billed runs, also the benchmark's prerequisites above. And for Codex, `codex` must be installed outside `$TMPDIR` and `/tmp`, or its runs without the skill are unable.

### 2. Check offline (no model, free)

```bash
bash evaluator/evals.test.sh
python3 lint-skills.py

# List the cases and their runs. Writes nothing, needs no TMPDIR.
python3 evaluator/follow_rate_evaluator.py --vendor codex --catalog
python3 evaluator/complete_rate_evaluator.py --catalog
```

The follow rate lists every skill's case, and each suite case as not run, with why; the complete rate lists only cases with an outcome check, a skill's or a suite's, each on both sides. A catalog exits 0 and prints its report as JSON on its last line.

### 3. Run (billed)

Start with one small case on each vendor:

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
python3 evaluator/follow_rate_evaluator.py --vendor claude --output skill-eval-claude-all
python3 evaluator/follow_rate_evaluator.py --vendor codex --concurrency 4 --output skill-eval-codex-all
python3 evaluator/complete_rate_evaluator.py --vendor codex --output skill-eval-codex-complete
```

On a model of your choice, say through Codex's app-server:

```bash
python3 evaluator/follow_rate_evaluator.py skills/cold-read/tests/evals/finds-planted-gaps \
  --vendor codex --model gpt-6.3-astra --output skill-eval-app-server
```

| Option | Meaning |
| ------ | ------- |
| selection | A case, a skill's eval directory, a skill directory, or `skills/` (default). |
| `--output` | A new directory, relative to `$TMPDIR`. Default `output/<UTC timestamp>`. |
| `--runs N` | 1 to 50. Default 3 (follow rate) or 10 a side (complete rate). |
| `--model` | The execution model only. Never the judge. |
| `--concurrency N` | `-j`, 1 to 8, default 1. Keep Codex at 4 or lower. |
| `--catalog` | List cases and runs; call no model. |

Exit status: `0` all passed or reached · `1` one failed or missed · `2` a run couldn't be judged or checked, or the cases changed while it ran · `130` interrupted.

<details>
<summary>More on output, isolation and Ctrl-C</summary>

- `--output` refuses, before writing anything: an absolute path, one climbing out with `..`, one that exists, and a `TMPDIR` that is unset or inside the repo. The evaluator prints the report's path when it ends.
- `--concurrency`: counts runs, each run of a case (or of a complete rate side) one; `report.json` records it. Each run keeps its own directory, `case-NNN[-side]/run-N/`, and the report keeps selection and run order. Runs at once share the rate limit. `report.json` is rewritten each time a run finishes, and a case's (or side's) line is printed when its last run has. Ctrl-C stops every running child: runs still going are recorded interrupted, finished ones kept, the rest pending.
- Each output holds `report.json`, a before-and-after SHA-256 manifest of the cases' source files (which must match), and a directory per case with its runs' evidence.
- Follow rate reports keep source identities, judgments, raw execution evidence, scores and coverage. Codex runs through its app-server, which records Skill and Agent calls and the selected Stop hook. Judgments it can't make stay unable.
- Complete rate reports keep each run's outcome, on each side of a case.
  - Claude Code runs directly, on both sides, with its sandbox on and only the case's own allowed tools plus Bash, Write, Edit and Agent (and Skill, with the skill). No settings, skills, plugins (built-in ones turned off) or MCP servers but the run's own; with the skill, the case's skills and their hooks. A run whose own start lists more is unable.
  - Codex without the skill is denied every place a copy of a skill is known to lie: all of `$TMPDIR` and `/tmp`, the user's installed skills, and the case's skills in the checkout. It's unable if Codex itself lists one of the case's skills.
- Each run records its token counts and duration. Only the pinned CLI versions run.

</details>
