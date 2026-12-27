# deepen: layout and tests

For working on this skill in this repo. `install.sh` leaves `tests/` out, so this file isn't installed.

## Layout

- `SKILL.md` — the skill; `agents/openai.yaml` — its Codex entry. No scripts.
- `tests/` — the test below, and `tests/evals/`, one folder per behaviour case.

## Tests

Offline, run from the repo root. `python3 lint-skills.py` checks that every `*.test.sh` here is listed below.

- `bash skills/deepen/tests/evals.test.sh` — the cases in `skills/deepen/tests/evals/`: that each loads, that its prompt fits its case, that empty-arguments-asks' asks grader passes a reply whose question names the prompt and fails one with no question or a question naming something else, and that no case has an `llm` grader

The behaviour evals in `tests/evals/` are billed model runs, out of CI; CLAUDE.md, under Layout, says how to run them by hand.
