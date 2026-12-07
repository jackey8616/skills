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

### Codex Cloud

Codex Cloud doesn't load skills from `~/.agents/skills`: per its [cloud environments](https://developers.openai.com/codex/environments/cloud-environments) docs, only skills stored in the repository are available in cloud tasks. So install into the repository's `.agents/skills/`, which Codex scans from the working directory up to the repository root. Put this in the environment's setup script, which runs from the repository checkout:

```bash
curl -fsSL https://raw.githubusercontent.com/jackey8616/skills/main/install.sh -o /tmp/install.sh && bash /tmp/install.sh --repo .
```

The task's agent phase has no network, so the skills have to be in place when setup ends. The line downloads to a file before running it: with `curl … | bash`, a failed download hands bash nothing, and setup reports success with nothing installed.

`--repo <dir>` installs into the root of the repository `<dir>` is in, and nowhere in `$HOME`. It lists each skill it installs, and its manifest, in the repository's `.git/info/exclude`, so they can't be committed by accident and stay out of `git status` and of the diff `review-loop` reviews. Your own skills in `.agents/skills/` stay visible to git. Upgrades work as above; `bash install.sh --repo . --uninstall` removes the skills and their exclude lines. Pin a version with `SKILLS_REF=<tag-or-commit>` before `bash`.

Not yet confirmed: that Codex Cloud loads skills from an untracked, git-excluded `.agents/skills/`, and that a cached environment reruns its setup script after you change it. If your tasks don't list the skills, commit them instead: `git add -f .agents/skills`.

Test the installer (offline, throwaway `$HOME`):

```bash
bash install.test.sh
```

## Skills

How they fit together, in three diagrams: [docs/how-the-skills-fit.md](docs/how-the-skills-fit.md).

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
| [`skills-audit`](skills/skills-audit/SKILL.md) | Run a skill's behaviour evals in fresh agents, grade them, and improve the skill with you round by round, or benchmark it across models. Uses skill-creator's grader and viewer. |
| [`skills-replay`](skills/skills-replay/SKILL.md) | Replay merged PRs on a new model, once with no skills and once with your installed skills, and grade both against the original PR: its hidden tests, its checks, a rubric, and a blind comparison. Tracks per model what it can do on its own and what skills add. |

## Benchmark

The skills' behaviour evals are run by hand as periods, every few days to a week, on a Claude Code model or a Codex model, and each period is recorded in [`site/bench.db`](site/bench.db), a SQLite database. The dashboard, **https://jackey8616.github.io/skills/**, reads it in the browser and shows each skill's mean score, the mean of its cases' scores, period by period, each model labelled with its vendor, each case's score, the models side by side at one commit, each compared only on cases every model scored, and a table of periods: date, vendor, model, the CLI's version, the judge of its LLM graders, commit, runs per case and token counts, so you can tell whether a score moved with the model, the CLI, the judge, or the skills. It answers two questions apart. Does the agent follow the skill? That is the score, with the skill only. Is the result better with the skill? That is the outcome: for a case with an outcome check, the share of runs whose final tree passed it, with the skill and without it, each arm's tokens and time a run beside it.

Run a period from the repo root, with a clean working tree:

```bash
TMPDIR=~/.eval-tmp python3 bench/bench.py period --model <model-id>                  # Claude Code
TMPDIR=~/.eval-tmp python3 bench/bench.py period --vendor codex --model <model-id>   # Codex
```

Both vendors run through `evals.py` (below): `period` runs `evals.py skills --backend <vendor>` once, three runs a case and ten for a case with an outcome check (`--outcome-runs 10`), prints the number of billed runs and asks before it starts. It runs up to four cases at once; `--concurrency <n>` (1 to 8) sets how many, passed to `evals.py --concurrency`. They share your account's rate limit, so lower it if runs start failing on one. `--ablation with-without` runs each case with an outcome check a second time, ten runs, with no skill loaded and its baseline prompt, on either vendor; the rest run with the skill only. An outcome check is a case's `post-check.sh`, with a `baseline-prompt.md` beside it, which `evals.py` runs on a copy of each run's final tree, in either arm, and a baseline prompt is its `baseline-prompt.md`, the same task asked as a user without the skill would ask it; [writing-cases.md](skills/skills-audit/references/writing-cases.md) has both. The dashboard then sets the outcome with the skill against the outcome without it, per case and over the cases that ran in both, an errored run left out of the rate; no skill gets a score without it, and the baseline's graders are neither shown nor counted. The default, `none`, runs with the skill only and still records the outcome of its runs. A Claude Code period keeps `evals.py`'s native judge, `claude plugin eval`'s own; a Codex period's LLM graders are judged by Codex, `--judge-transport codex`, on the judge model `eval_runner/pins.py` pins, through your `codex` sign-in: each vendor judges itself. Both use the `native` judge profile's prompt, three votes and majority, and the period records the judge's profile, transport and model.

Then it writes one period, with its vendor, CLI version (`claude --version` or `codex --version`, in the `claude_version` column), judge, token counts (input, cached input and output, over every run) and duration, a row per case with its runs, passes, errors and score, a row per case and arm with its runs, runs that reached the outcome, errors, token counts and duration, and how many runs reported each, which the dashboard's cost a run divides by, and a row per grader of each case: how many runs passed it, its type and config as the case defines it, the prose of its file at the commit, and an LLM judge's votes per run, into `site/bench.db`. A run `evals.py` couldn't score, `unable`, counts as an error, and the case's score is the mean of its runs that were scored; `evals.py` exiting 1 or 2 doesn't stop the period. A new period records token counts and leaves `cost_usd` empty, for both vendors, since Codex reports no cost; periods recorded before keep theirs. Nothing else goes in the database: no transcripts, replies, prompts, grader explanations and evidence, or the reason a run was unable, which can quote a run. A period with a run that errored, a case short of its runs or missing, is recorded and marked partial. `evals.py`'s full report and evidence stay in a `bench-*` directory under `TMPDIR`, whose path it prints. Commit `site/bench.db` and push to `main` to publish it.

Prerequisites, checked before any billed run:

- The CLI at the version `evals.py` pins, in [`eval_runner/pins.py`](eval_runner/pins.py): `claude` at `2.1.314 (Claude Code)` for a Claude Code period, signed in; `codex` at `codex-cli 0.166.0` for a Codex period, signed in (`codex login status`), which also judges its LLM graders. Any other version is refused, so a change in a CLI's evidence format can't silently change what a score means: moving to a new version means measuring it in `evals.py` first, then moving the pin.
- For Claude Code, `bubblewrap` (`bwrap`) and `socat`: granting Bash sandboxes each run, and on Linux that needs both. For Codex, `node`, which grades its regex and tool graders.
- PyYAML, which `evals.py` reads the cases with.
- `TMPDIR` set to an existing directory outside `/tmp`, `/var/tmp` and the repo, since the sandbox denies writes under those.
- `ast-grep` 0.39.5 on PATH, for setup-annotation-guard's evals, which can't install it inside the sandbox. CLAUDE.md, under "Layout", has the steps, pinned by hash.
- A clean working tree, so the commit it records is the one that ran. `site/bench.db` itself doesn't count.

`python3 bench/bench.py ingest --db <path> <report.json>…` records a period from `evals.py` reports you already have, and runs nothing: the vendor, CLI version, model, commit and runs per case are the report's, and a `--model`, `--claude-version` or other value that disagrees is refused, as is a report judged by another vendor than its own: each vendor judges itself. It no longer takes `claude plugin eval --json` files. `bash bench.test.sh` tests it, and `period` with a fake `evals.py`, `claude` and `codex`, offline.

The dashboard is `site/`, plain HTML and JS with [sql.js](https://sql.js.org) from a CDN, pinned by version and SRI hash; there is no build step. To view it locally: `cd site && python3 -m http.server`, then open http://localhost:8000. `.github/workflows/pages.yml` publishes `site/` to GitHub Pages on each push to `main` that changes it. Enable Pages once: in the repo's Settings → Pages, set Source to "GitHub Actions".

## Evaluate existing behaviour cases

`python3 evals.py --backend claude|codex --output <new-directory-outside-repo>`
selects the same existing cases for either backend. Reports retain source
identities, original judgments, raw execution evidence, scores and separate
coverage. Codex runs through its app-server, which records Skill and Agent
calls and the selected Stop hook; `--judge-transport claude-cli` uses an existing
Claude subscription for the original LLM judgments. Unsupported or unobserved
judgments remain unable to evaluate. A case with a `post-check.sh` and a
`baseline-prompt.md` records each run's outcome; `--ablation with-without` runs
such a case a second time with no skill loaded and that prompt, on either backend: `report.json`
keeps both arms. Each run records its token counts and duration. Only the
pinned CLI versions run (`eval_runner/pins.py`).
See [running and verifying the adapters](docs/evaluations.md) for dependencies,
known limitations, offline tests, and the billed verification commands.
