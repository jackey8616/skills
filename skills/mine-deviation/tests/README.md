# mine-deviation: layout and tests

For working on this skill in this repo. `install.sh` leaves `tests/` out, so this file isn't installed.

## Layout

- `SKILL.md` — the skill; `agents/openai.yaml` — its Codex entry.
- `scripts/source.sh` — where to file against a skill. `scripts/draft.sh` — writes the issue draft outside any repository. `scripts/report.sh` — the Reply block.
- `tests/` — the tests below; `tests/fixture/` — the failing app and skills source the cases build on; `tests/evals/`, one folder per behaviour case.

## Tests

Offline, run from the repo root. `python3 lint-skills.py` checks that every `*.test.sh` here is listed below.

- `bash skills/mine-deviation/tests/evals.test.sh` — the cases in `skills/mine-deviation/tests/evals/`: that each loads, that its fixture holds the failing app and the skills source its case says, that each post-check passes and fails where it should, that each grader on what `report.sh` and `draft.sh` printed, in the result of the call that ran them, on what a draft holds or leaves out, written by `draft.sh`, a Write or a shell redirect, on the source and on the question, run by node as JavaScript, passes and fails the made-up traces and replies it should, the same block or draft printed by anything else among the fails, and that each git-write grader catches every git write it names, one starting a later line of a command, or behind a wrapper, if, while, until or !, among them, and no command that only reads the repo or mentions a git write. Needs `node`
- `bash skills/mine-deviation/tests/draft.test.sh` — `skills/mine-deviation/scripts/draft.sh`, which writes an issue draft outside any repository: the draft byte for byte at `$MINE_DEVIATION_HOME`, else `${TMPDIR:-/tmp}/mine-deviation/`, printed back with its status line last, the same name replacing it; a bad name, an empty draft and a directory inside a git work tree refused, with nothing written
- `bash skills/mine-deviation/tests/source.test.sh` — `skills/mine-deviation/scripts/source.sh`, which finds where to file against a skill: a manifest beside it that names it, the plugin it was installed in and each ref that gives, a checkout with a GitHub origin over https or ssh, each way of finding neither (no manifest or one that doesn't name it or can't be read, no repository, no origin, an origin not on GitHub) with its `SOURCE none` line, the refusals, and that it writes nothing
- `bash skills/mine-deviation/tests/report.test.sh` — `skills/mine-deviation/scripts/report.sh`, the Reply block: the block for each outcome, byte for byte; an unknown outcome, a missing, empty, two-line or repeated field, and an unknown argument refused, with nothing on stdout; and no file written

The behaviour evals in `tests/evals/` are billed model runs, out of CI; CLAUDE.md, under Layout, says how to run them by hand.
