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

The skills' behaviour evals are run by hand as periods, every few days to a week, and each period is recorded in [`site/bench.db`](site/bench.db), a SQLite database. The dashboard, **https://jackey8616.github.io/skills/**, reads it in the browser and shows each skill's pass rate period by period, each case's score, and a table of periods: date, model, `claude --version`, commit and runs per case, so you can tell whether a score moved with the model, the CLI, or the skills.

Run a period from the repo root, with a clean working tree:

```bash
TMPDIR=~/.eval-tmp python3 bench/bench.py period --model <model-id>
```

It runs every skill's evals, from `skills/` with `--eval-dir <name>/tests/evals`, three runs a case, with the flags in `skills/skills-audit/SKILL.md` section 8, prints the number of billed runs (cases × 3; 55 cases is 165 runs) and asks before it starts. It runs up to four of them at once; `--concurrency <n>` (1 to 8) sets how many, passed to `claude plugin eval --concurrency`. They share your account's rate limit, so lower it if runs start failing on one. `--ablation with-without` runs every case a second time with no skill loaded, as a baseline, for twice the runs; the dashboard then shows each skill's pass rate without it, each case's score without it, and a 2×2 of graders: passing with the skill or not, against without it or not. The default, `none`, runs with the skill only. Then it writes one period, a row per case with its runs, passes and score, and a row per grader of each case: how many runs passed it, its type and config as the case defines it, the prose of its file at the commit, and an LLM judge's votes per run, into `site/bench.db`. Nothing else goes in the database: no transcripts, replies, or grader explanations and evidence, which can quote a run. A run that fails partway is recorded and marked partial. The full `--json` and HTML reports stay in a `bench-*` directory under `TMPDIR`, whose path it prints. Commit `site/bench.db` and push to `main` to publish it.

Prerequisites, checked before any billed run:

- `claude` on PATH, signed in.
- `bubblewrap` (`bwrap`) and `socat`: granting Bash sandboxes each run, and on Linux that needs both.
- `TMPDIR` set to an existing directory outside `/tmp`, `/var/tmp` and the repo, since the sandbox denies writes under those.
- `ast-grep` 0.39.5 on PATH, for setup-annotation-guard's evals, which can't install it inside the sandbox. CLAUDE.md, under "Layout", has the steps, pinned by hash.
- A clean working tree, so the commit it records is the one that ran. `site/bench.db` itself doesn't count.

`python3 bench/bench.py ingest …` records a period from `--json` files you already have, and runs nothing; `bash bench.test.sh` tests it, and `period` with a fake `claude`, offline.

The dashboard is `site/`, plain HTML and JS with [sql.js](https://sql.js.org) from a CDN, pinned by version and SRI hash; there is no build step. To view it locally: `cd site && python3 -m http.server`, then open http://localhost:8000. `.github/workflows/pages.yml` publishes `site/` to GitHub Pages on each push to `main` that changes it. Enable Pages once: in the repo's Settings → Pages, set Source to "GitHub Actions".

## Evaluate existing behaviour cases

`python3 evals.py --backend claude|codex --output <new-directory-outside-repo>`
selects the same existing cases for either backend. Reports retain source
identities, original judgments, raw execution evidence, scores and separate
coverage. Codex runs through its app-server, which records Skill and Agent
calls and the selected Stop hook; `--judge-transport claude-cli` uses an existing
Claude subscription for the original LLM judgments. Unsupported or unobserved
judgments remain unable to evaluate.
See [running and verifying the adapters](docs/evaluations.md) for dependencies,
known limitations, offline tests, and the billed verification commands.
