# cold-read: layout and tests

For working on this skill in this repo. `install.sh` leaves `tests/` out, so this file isn't installed.

## Layout

- `SKILL.md` — the skill; `agents/openai.yaml` — its Codex entry.
- `references/reader-prompt.md` — the prompt the fresh reader is given.
- `scripts/resolve.sh` — which document to read: a file, or an issue fetched to a file outside the tree. `scripts/pass.sh` — passes the reader's reply back with its fingerprint. Both share `scripts/cold_read.py`.
- `tests/` — the tests below, and `tests/evals/`, one folder per behaviour case.

## Tests

Offline, run from the repo root. `python3 lint-skills.py` checks that every `*.test.sh` here is listed below.

- `bash skills/cold-read/tests/evals.test.sh` — the cases in `skills/cold-read/tests/evals/`: that each loads, that each allows `Agent` so a reader can be started, and that its fixture holds what its case says: the planted gaps, the README's definition, the answer in the invoking message, the file the message names, and the path with no file behind it; that each grader on the reader's call (the reader prompt, the document it names, nothing of the user's answer, or no reader started at all), the reader's reply, `resolve.sh`'s and `pass.sh`'s output, or the question asked, run by node as JavaScript, passes the traces and replies it should and fails the rest, the scripts' output in them as they print it here; and that each git-write grader catches every git write it names, one starting a later line of a command, or behind a wrapper, if, while, until or !, among them, and no command that only reads the repo or mentions a git write. Needs `node`
- `bash skills/cold-read/tests/resolve.test.sh` — `skills/cold-read/scripts/resolve.sh`, which document a cold read reads, in a throwaway repo with a fake `gh` on PATH: a file, an issue as `#<n>`, `<owner>/<repo>#<n>` or its URL, fetched to a file outside the working tree; each `COLD-READ unavailable` reason, a path with no file and a pull request among them; and `ASK` for no arguments, two paths, a directory and text that is not one document
- `bash skills/cold-read/tests/pass.test.sh` — `skills/cold-read/scripts/pass.sh`: a reader's reply passed through verbatim after the line naming the document and the `COLD-READ sha256=` fingerprint of the rest, `--second`, its `COLD-READ guesses=<n>` line printed plain; a reply with no such last line refused, and `COLD-READ unavailable reason=no-read` when the second is; and that it writes no file

The behaviour evals in `tests/evals/` are billed model runs, out of CI; CLAUDE.md, under Layout, says how to run them by hand.
