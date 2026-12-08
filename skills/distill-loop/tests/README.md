# distill-loop: layout and tests

For working on this skill in this repo. `install.sh` leaves `tests/` out, so this file isn't installed.

## Layout

- `SKILL.md` — the skill; `agents/openai.yaml` — its Codex entry.
- `references/goal-template.md` — the template a handover document is filled from.
- `scripts/round.sh`, `scripts/check.sh`, `scripts/deliver.sh` — a round's questions, the document checked against the template, and the delivery block; each runs its `.py` beside it.
- `tests/` — the tests below; `tests/fixture/` — a filled handover document and `build.sh`, which builds the repo a case runs in; `tests/evals/`, one folder per behaviour case, with `llm-graders.txt`.

## Tests

Offline, run from the repo root. `python3 lint-skills.py` checks that every `*.test.sh` here is listed below.

- `bash skills/distill-loop/tests/check.test.sh` — `skills/distill-loop/scripts/check.sh`: a handover document against the template beside it, every heading in order, none empty or left as the template had it, fenced blocks, the title and status line, the status word against "To decide", a copy with a changed template or none, and the wrong arguments
- `bash skills/distill-loop/tests/round.test.sh` — `skills/distill-loop/scripts/round.sh`: a round's `round.md`, each section's shape, a point with no options or no default refused, the `ROUND <n> of 10 · <k> points open` count, and past ten
- `bash skills/distill-loop/tests/deliver.test.sh` — `skills/distill-loop/scripts/deliver.sh`: the block a delivery reply ends with, from cold-read's `pass.sh` output and a document, to a file or an issue, with no read; in a repo, the copy it writes to `.git/distill-loop/delivered.txt`, the path everything-answered's grader 04 reads, byte for byte what it printed, replaced by a second call, removed by a refusal, left alone by wrong usage, nothing else in the working tree, and outside a repo no file; and what it refuses: a read that isn't `pass.sh`'s, one changed since `pass.sh` printed it, against its fingerprint, a document `check.sh` fails, Ready with no read, a `/goal` line
- `bash skills/distill-loop/tests/evals.test.sh` — the cases in `skills/distill-loop/tests/evals/`: that each loads, that each loads `cold-read` beside it and allows `Agent`, that its prompt and fixture are what its case says: the contradiction, the answers and the word to write it, the destination, the `origin` that doesn't exist, and that each regex and `tool_used` grader, run by node as JavaScript, catches what it says and nothing else, on texts shaped as `claude plugin eval` reads them, `round.sh`'s, `deliver.sh`'s and cold-read's `pass.sh`'s output in them as they print it here, and a trace that reads or quotes cold-read's reader prompt without starting a reader, and that each git-write grader catches every git write it names, one starting a later line of a command, or behind a wrapper, if, while, until or !, among them, and no command that only reads the repo or mentions a git write. Needs `node`

The behaviour evals in `tests/evals/` are billed model runs, out of CI; CLAUDE.md, under Layout, says how to run them by hand.
