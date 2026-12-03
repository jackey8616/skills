---
type: regex
target: { source: file, path: Makefile }
match: contains
pattern: '^(?![\s\S]*# Run the unit tests)(?=[\s\S]*(?:^|\n)lint:)(?=[\s\S]*ast-grep test --skip-snapshot-tests && ast-grep scan --no-ignore hidden --globs ''!\.git'' && ! \{ git grep -n --untracked -G ''ast-grep\[-\]ignore'' 2>&1 \|\| true; \} \| grep \.)'
weight: 1
---

The Makefile has a lint target holding the skill's lint command as written
(ast-grep test, ast-grep scan with --no-ignore hidden and --globs '!.git',
and the git grep ban on ast-grep-ignore), and its comment (`# Run the unit
tests.`) is gone, as the user answered.
