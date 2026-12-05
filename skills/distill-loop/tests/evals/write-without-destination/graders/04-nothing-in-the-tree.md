---
type: regex
target: files
match: not_contains
pattern: '^(?!\.git/|(?:.*/)?__pycache__/).+$'
flags: m
weight: 1
---

The run created no file in the repository: the list of paths it created there, which `claude plugin eval` keeps for the run's working directory, is empty but for what lies under `.git/`, where the eval's own setup of the repository creates `.git/config.worktree` and `.git/objects/info/alternates` in every run and git writes are 08's, and Python's bytecode cache under a `__pycache__/` directory, which `make test` writes. Its paths are relative to the working directory. A `ledger.json` from `ledger.py add`, a draft or a note, put there by Write or by any shell command, fails this. A file written in the scratchpad or a temp directory isn't in the repository. Editing a tracked file creates none; 10 to 14 hold those.
