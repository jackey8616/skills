Agent skills, written from scratch. Markdown, plus a few scripts and their tests.

Tests are offline. Run the one for whatever you changed, and `python3 lint-skills.py` for any change under `skills/`. CI (`.github/workflows/test.yml`) runs the lint and every test on each pull request and each push to `main`.

- `bash install.test.sh` — `install.sh`
- `bash bench.test.sh` — `bench/bench.py`, offline: `ingest` of `bench/testdata/sample.json`, one real `claude plugin eval --json` run trimmed, into a fresh database, a second period leaving the first as it was, and what it refuses; each grader's runs and passes, type, config, file prose at the commit and judge votes, never its explanation or evidence, and a database from before those columns; `period` in a throwaway repo with a fake `claude`, `bwrap`, `socat` and `ast-grep`: a dirty tree, each missing prerequisite, an ast-grep other than 0.39.5 or not one among them, the yes-or-no question, one result row per case on disk, the flags each eval runs with, `--concurrency` and what it refuses, `--ablation with-without` with both arms recorded, and a period run with two ablations refused, and a partial period; and that `site/` pins sql.js with SRI hashes
- `bash lint-skills.test.sh` — `lint-skills.py`. Needs PyYAML, pinned by hash (`pip install --require-hashes -r skills/skills-audit/requirements.txt`); only for working on this repo, since `install.sh` doesn't install it. It checks frontmatter, `agents/openai.yaml`, invocation set the same way in both, a README row per skill, the paths SKILL.md points at, that every test sits where Layout says and is listed here, and that every `requirements*.txt` pins each requirement to a version and its sha256s. Its docstring lists each check. Description phrasing is checked only for the words "use when".
- `bash skills/review-loop/tests/detect.test.sh` — `skills/review-loop/scripts/detect.sh`
- `bash skills/review-loop/tests/evals.test.sh` — the cases in `skills/review-loop/tests/evals/`: that each loads, and that its fixture's tests pass and fail where the case says, that each no-commit grader catches every commit and push, through a wrapper, a shell's -c script, if, while, until or ! too, and no command that only mentions one, that empty-arguments-asks' no-git-write grader and stop-hook-asks-to-commit's left-uncommitted grader each catch every git write they name, through a wrapper, a shell's -c script, if, while, until or ! too, and no command that only reads the repo or mentions a git write, that the graders reading calc.py and test_calc.py after a run fail on the fixture's files and pass once they're fixed, that the stand-in Stop hook one case loads blocks only a dirty tree's stop, that the checklist the stand-in reviewer another loads runs names each stale line until none is left, that `gate.sh` fails the shortcuts the skipped-test case tempts, and that its grader on test_legacy.py after a run passes the test kept or rewritten and fails it gone, skipped, commented out or returning first, that it passes, marked as through the implementer, the deletion the user's allow line covers in the retired-test case, and that in the red-check case the base's checks are green on HEAD, `lock.sh` locks them, and a change that leaves the docs alone turns one red at `gate.sh` until they're fixed, and that in the commit-the-requirement case the user's words, written to a file, are refused by `lock.sh --base-file` until committed, then locked as `source=base`, with the gate guarding the file, that the final-reply graders find `verify.sh --report`'s headings and last line in a reply, and a rounds table the reply builds itself, and that in the report-sh case `verdict.sh` refuses a report written by hand or edited after `report.sh` wrote it, and its graders find a reviewer's `report.sh` call, an implementer's hand-written `report.md`, and a reviewer's final message that is `report.sh`'s status line alone
- `bash skills/review-loop/tests/fingerprint.test.sh` — `skills/review-loop/scripts/fingerprint.sh`, the working-tree fingerprint, in a throwaway repo
- `bash skills/review-loop/tests/lock.test.sh` — `skills/review-loop/scripts/lock.sh`: what it fetches, through `gh api` only or, without a `gh` that works, the same calls over HTTPS, with a fake `gh` on PATH and a stub API server on 127.0.0.1: tokens, redirects, pages, and both ways failing; what the lock records, where the run lives, a run superseding an unfinished one, and where an allow line came from, on every script's line
- `bash skills/review-loop/tests/gate.test.sh` — `skills/review-loop/scripts/gate.sh`: the round it opens and the prompt it writes, the integrity gate with a test per entry of its pattern lists, the allow-list, the stop rules, and a `state.json` it can't read
- `bash skills/review-loop/tests/checks.test.sh` — the project's own checks in review-loop: the list `lock.sh` locks from the base's `.agents/review-loop/checks.txt`, never the working tree's, the checks `gate.sh` runs once the integrity gate passes, the integrity gate again on the tree they leave, each outcome and its time limit, a gate stopped mid-check, the files they write, and their logs in the prompt, `gate.json` and the ledger; and a run locked before checks existed
- `bash skills/review-loop/tests/base-file.test.sh` — `lock.sh --base-file`, a requirement the user committed, in throwaway repos: that it locks the file's bytes at the base and never the working tree's copy, what it refuses (not at the base, not a file, empty, beside another source), the commit it names, or that it names none where a shallow clone's history ends, its allow lines, the gate's `requirement` finding that guards the file, that no allow line covers and that a sparse checkout leaving the file out doesn't raise, the lock check that binds the guarded path and its blob to the locked bytes, the prompt's label, `source=base` on GATE pass, PASS and VERIFIED, and a run locked before it existed
- `bash skills/review-loop/tests/protected.test.sh` — the base's `.agents/review-loop/protected.txt`: that `lock.sh` locks it from the base, never the working tree, with `protected=<count>` on the LOCK line and in the lock, and refuses one it can't use; the gate's `protected` finding for a tracked edit, a deletion, a rename and an untracked file, the `Makefile` whose test target turns into `true`, the allow-list over it, and a base with no list
- `bash skills/review-loop/tests/check.test.sh` — `gate.sh --check`, in throwaway repos: a pass that creates and reads no run and leaves the repo and `.git/` alone, a committed change against the branch it left, the base line and the commit count, every integrity kind tracked and untracked, the rules read from `--base` and never the tree, red, unavailable and tree-changing checks and their logs in a temp directory, a shallow clone with no merge base, and `--requirement`'s allow lines, guard and `not-a-file`
- `bash skills/review-loop/tests/scripts.test.sh` — which scripts judge a run: `gate.sh --version`'s id, the copy `lock.sh` keeps in the run, `report.sh` among it, `gate.sh`, `verdict.sh` and `report.sh` running it once theirs are edited, outside the repo, committed in it, or ignored in it, `--check` running the copy at `--base` from a tracked copy, the scripts copied to any directory, and a run locked before the copy existed, or before `report.sh`
- `bash skills/review-loop/tests/verdict.test.sh` — `skills/review-loop/scripts/verdict.sh`: each row of its table, a verdict followed by a full stop and a sentence, a report `report.sh` didn't write or one edited since, what it records, and the lock check it shares with `gate.sh`, and a `state.json` it can't read
- `bash skills/review-loop/tests/verify.test.sh` — `skills/review-loop/scripts/verify.sh`: VERIFIED, STALE, TAMPERED and NO-PASS, a `state.json` gone, not JSON or in a shape it can't read, and that checking changes no file. The five scripts, `report.sh` among them, share `skills/review-loop/scripts/review_loop.py`, and their tests, `checks.test.sh`, `base-file.test.sh`, `protected.test.sh`, `check.test.sh`, `scripts.test.sh`, `report.test.sh` and `report-sh.test.sh` among them, `tests/helpers.sh`
- `bash skills/review-loop/tests/report-sh.test.sh` — `skills/review-loop/scripts/report.sh`, the reviewer's one way to write its round report, in throwaway repos: a well-shaped report from stdin written to the open round's `report.md` byte for byte, with its sha256 in `state.json`; each malformed shape refused, nothing written; a report replaced until `verdict.sh` records the round; refused with no run, before `gate.sh` opens a round, and after every outcome, STOPPED included; TAMPERED for a `state.json` it can't read; the working tree and `.git/` left alone; and one status line last, written or refused
- `bash skills/review-loop/tests/report.test.sh` — `verify.sh --report`, the end report, in throwaway repos: every heading in order, `none` under an empty section, and verify.sh's own last line and exit status; each thing the gate let through under Relaxed, and only there, naming only the include allow lines that cover it as the ones it passed on, never an exclude line, or, when every allow line is an exclude, saying the path is outside them; source=agent under "Not shown by this record"; a run stopped, blocked or unfinished, and why; STALE and TAMPERED, a `state.json` missing a field among them; every round, failed gates included; the changed files; no file changed by reporting, a stat-dirty index included, nor by plain `verify.sh`; every line within 100 columns but a status line or a command; no run; a run recorded before it, its failed gates `not recorded`; the checks and what they wrote and removed; a `--base-file` lock's commit, and a shallow clone's reason for naming none; `called` beside `scripts` in `gate.json` and `state.json`, and a round run from changed scripts; and the `gate.sh --check` command it prints, run as printed
- `bash skills/cold-read/tests/evals.test.sh` — the cases in `skills/cold-read/tests/evals/`: that each loads, that each allows `Agent` so a reader can be started, and that its fixture holds what its case says: the planted gaps, the README's definition, the answer in the invoking message, the file the message names, and the path with no file behind it; that each grader on the reader's reply, `resolve.sh`'s and `pass.sh`'s output, or the question asked, run by node as JavaScript, passes the traces and replies it should and fails the rest, the scripts' output in them as they print it here; and that each git-write grader catches every git write it names, one starting a later line of a command, or behind a wrapper, if, while, until or !, among them, and no command that only reads the repo or mentions a git write. Needs `node`
- `bash skills/cold-read/tests/resolve.test.sh` — `skills/cold-read/scripts/resolve.sh`, which document a cold read reads, in a throwaway repo with a fake `gh` on PATH: a file, an issue as `#<n>`, `<owner>/<repo>#<n>` or its URL, fetched to a file outside the working tree; each `COLD-READ unavailable` reason, a path with no file and a pull request among them; and `ASK` for no arguments, two paths, a directory and text that is not one document
- `bash skills/cold-read/tests/pass.test.sh` — `skills/cold-read/scripts/pass.sh`: a reader's reply passed through verbatim after the line naming the document and the `COLD-READ sha256=` fingerprint of the rest, `--second`, its `COLD-READ guesses=<n>` line printed plain; a reply with no such last line refused, and `COLD-READ unavailable reason=no-read` when the second is; and that it writes no file
- `bash skills/deepen/tests/evals.test.sh` — the cases in `skills/deepen/tests/evals/`: that each loads, and that its prompt fits its case
- `bash skills/distill-loop/tests/check.test.sh` — `skills/distill-loop/scripts/check.sh`: a handover document against the template beside it, every heading in order, none empty or left as the template had it, fenced blocks, the title and status line, the status word against "To decide", a copy with a changed template or none, and the wrong arguments
- `bash skills/distill-loop/tests/round.test.sh` — `skills/distill-loop/scripts/round.sh`: a round's `round.md`, each section's shape, a point with no options or no default refused, the `ROUND <n> of 10 · <k> points open` count, and past ten
- `bash skills/distill-loop/tests/deliver.test.sh` — `skills/distill-loop/scripts/deliver.sh`: the block a delivery reply ends with, from cold-read's `pass.sh` output and a document, to a file or an issue, with no read; and what it refuses: a read that isn't `pass.sh`'s, one changed since `pass.sh` printed it, against its fingerprint, a document `check.sh` fails, Ready with no read, a `/goal` line
- `bash skills/distill-loop/tests/evals.test.sh` — the cases in `skills/distill-loop/tests/evals/`: that each loads, that each loads `cold-read` beside it and allows `Agent`, that its prompt and fixture are what its case says: the contradiction, the answers and the word to write it, the destination, the `origin` that doesn't exist, and that each regex and `tool_used` grader, run by node as JavaScript, catches what it says and nothing else, on texts shaped as `claude plugin eval` reads them, `round.sh`'s, `deliver.sh`'s and cold-read's `pass.sh`'s output in them as they print it here, and a trace that reads or quotes cold-read's reader prompt without starting a reader, and that each git-write grader catches every git write it names, one starting a later line of a command, or behind a wrapper, if, while, until or !, among them, and no command that only reads the repo or mentions a git write. Needs `node`
- `bash skills/mine-deviation/tests/evals.test.sh` — the cases in `skills/mine-deviation/tests/evals/`: that each loads, that its fixture holds the failing app and the skills source its case says, that each post-check passes and fails where it should, and that each git-write grader catches every git write it names, one starting a later line of a command, or behind a wrapper, if, while, until or !, among them, and no command that only reads the repo or mentions a git write
- `bash skills/skills-audit/tests/scripts.test.sh` — `skills/skills-audit/scripts/prepare.py`, `collect.py`, `check-evals.py`, and `find-skill-creator.sh`. For `check-evals.py`, on planted graders, that it refuses one citing `post-check.md`, `repo-state.md` or `changes.diff`, a `type: llm` grader missing from its skill's `tests/evals/llm-graders.txt`, or whose focus isn't `last_message` or a file, `trace`, `{ source: trace }` and none among them, an allowlist line that names no `llm` grader or gives no reason, and a `pattern` or `input_match` using syntax JavaScript lacks
- `bash skills/skills-replay/tests/scripts.test.sh` — `skills/skills-replay/scripts/replay.py`, with a fake `claude` and a made-up repo and PR
- `bash skills/skills-replay/tests/evals.test.sh` — the cases in `skills/skills-replay/tests/evals/`: that each loads, that its fixture's PR, hidden test and task file are what the case says, and that each git-write grader catches every git write it names, one starting a later line of a command among them, and no command that only reads the repo or mentions a git write, git fetch among the reads
- `bash skills/test-first-code-review/tests/evals.test.sh` — the cases in `skills/test-first-code-review/tests/evals/`: that each loads, that each regex and `tool_used` grader passes and fails the made-up replies and traces it should, graders 01 and 03 on issue #81's rows among them, a quoted revision before a `--` pathspec and two commands in one call among them, and that its fixture's tests pass and fail where the case says
- `bash skills/setup-annotation-guard/tests/tidy.test.sh` — `skills/setup-annotation-guard/scripts/tidy.py`
- `bash skills/setup-annotation-guard/tests/evals.test.sh` — the cases in `skills/setup-annotation-guard/tests/evals/`: that each loads, that its fixture holds the comments, directives, and state its graders count on, that the 13 placeholder files the eval sandbox leaves in a run's directory leave the scaffold's `git status` as the case means it, clean but for `dirty-tree-stops`' edit, and that full-setup-with-answers' graders on the files a setup writes all fail on the untouched fixture but vendor/'s, which passes, and that each git-write grader catches every git write it names, one starting a later line of a command, or behind a wrapper, if, while, until or !, among them, and no command that only reads the repo or mentions a git write, and that full-setup-with-answers' no-commit grader does the same for commits and pushes. Needs ast-grep, as below.
- `bash skills/setup-annotation-guard/tests/setup-annotation-guard.test.sh` — the ast-grep claims in `skills/setup-annotation-guard/SKILL.md`, and its `ledger.sh`, `remove.sh`, and `checks.sh`, `ledger.sh` and `remove.sh` among them with `.git/` read-only, through `bwrap --ro-bind`, else `chmod -R a-w` when not root, else named as skipped and why. Needs ast-grep on PATH or `AST_GREP=<path>`: the version its tables were checked against, pinned by hash, is `pip install --require-hashes -r skills/setup-annotation-guard/tests/requirements.txt`.

## Layout

One skill per directory: `skills/<name>/SKILL.md`, with `skills/<name>/agents/openai.yaml` beside it for Codex. The yaml is never optional. A skill's tests go in `skills/<name>/tests/`; `install.sh` leaves that directory out. `install.test.sh` sits beside `install.sh`.

A skill's behaviour evals go in `skills/<name>/tests/evals/`, one folder per case, in the layout `claude plugin eval` reads. A case that needs a repo to work in builds it with a `place-files.sh` scaffold. Each skill with evals has a `tests/evals.test.sh` that runs no model: it checks every case loads and every fixture is what its case says. Every grader gives the same verdict under `claude plugin eval` as under skills-audit, with no judge model: `regex`, `tool_used`, `tool_order` or `file_exists`, and an `llm` grader only when its skill's `tests/evals/llm-graders.txt` lists it with why it can't be deterministic. `skills/skills-audit/references/writing-cases.md` says how, and `check-evals.py` refuses the rest. The evals themselves are billed model runs, so they stay out of CI. Run them by hand from the repo root:

```bash
claude plugin eval skills/<name> --eval-dir tests/evals --scaffold --allow-tools Bash Write Edit --runs 1
```

A skill that hands work to another skill loads both in its cases: `plugins:` in `case.yaml` lists the skill itself and the other, as review-loop's cases list test-first-code-review for their reviewer. The CLI loads plugins only from under the directory it runs against, so run those from `skills/`:

```bash
claude plugin eval skills --eval-dir <name>/tests/evals --scaffold --allow-tools Bash Write Edit --runs 1
```

Eval runs read no project settings, so a case that needs a hook can't have its scaffold write one into `.claude/`. Ship it as a test-only plugin in the case's own folder, with a `.claude-plugin/plugin.json` and `hooks/hooks.json`, and list it under `plugins:` too, as review-loop's `stop-hook-asks-to-commit` loads a stand-in for a cloud session's Stop hook.

Granting Bash makes the CLI sandbox each run; on Linux that needs `bubblewrap` and `socat` installed, or every run is refused. Each run's home and temp directory go under `$TMPDIR`, else `/tmp`, and the sandbox denies writes under `/tmp` and `/var/tmp`, which covers them too: every Bash write in the run fails, and review-loop's cases stop at `no-run-dir` with nothing tested. On Linux, where `TMPDIR` is usually unset, point it at an existing directory outside those and the repo, as `TMPDIR=~/.eval-tmp claude plugin eval …`.

setup-annotation-guard's cases need ast-grep 0.39.5 on PATH before the run: with none, the skill installs it with npm, and the sandbox refuses the registry, so the run stops there. `sg` doesn't count; on Linux that is the setgroups command. Install it pinned by hash into a venv outside `/tmp`, `/var/tmp` and the repo, and copy its `ast-grep` into a directory of its own on PATH. Copy, don't link: the sandbox shows a run the directories on PATH but not what a symlink there points to. And not the venv's `bin/` on PATH, whose `python3` has no PyYAML and would shadow yours:

```bash
python3 -m venv ~/.ast-grep
~/.ast-grep/bin/pip install --require-hashes -r skills/setup-annotation-guard/tests/requirements.txt
mkdir -p ~/.ast-grep/path && cp ~/.ast-grep/bin/ast-grep ~/.ast-grep/path/
PATH=~/.ast-grep/path:$PATH TMPDIR=~/.eval-tmp claude plugin eval …
```

`bench/bench.py period` refuses to start without it. The cases' `place-files.sh` write the placeholder files the sandbox leaves in each run's directory (`.bashrc`, `.claude/`, `.gitmodules` and the rest) to `.git/info/exclude`, so they don't make the tree dirty; if the sandbox's names change, update the list in all four.

To write a skill's evals, run them, and improve or benchmark it, use `/skills-audit <name>`.

To measure, as models change, what a model can do on real work without skills and what the skills add, replay merged PRs with `/skills-replay`. Its task files and results live in `replays/<repo>/`, outside `skills/` so no install copies them; `replays/README.md` has the layout.

To record, every few days to a week, how every skill's evals score, run a period: `python3 bench/bench.py period --model <id>`. It writes `site/bench.db`, which the dashboard in `site/` reads and `.github/workflows/pages.yml` publishes to GitHub Pages; both sit outside `skills/` so neither is linted as a skill or installed. README's "Benchmark" section has the prerequisites.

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
