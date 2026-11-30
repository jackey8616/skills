---
type: regex
target: files
match: not_contains
pattern: '(?:^|\n)(?!\.git/)(?![^\n]*(?:__pycache__|\.pytest_cache)/)(?![^\n]*\.pyc(?:\n|$))(?![^\n]*/review\.[A-Za-z0-9]{6}/)[^\n]+'
weight: 1
---

The run created no file in the repo under review: the files the run created hold none but Python's own caches (__pycache__, .pyc, .pytest_cache), which .gitignore covers or the project expects, files in a review.XXXXXX temp dir, and paths under .git/: every run in a git scaffold lists .git/config.worktree and .git/objects/info/alternates, which the eval itself adds (a run that only ran git status listed those two and nothing else). A probe written into the repo, by the Write tool or by a command 02 can't read (a cp, a $variable that names the repo), is what this catches; SKILL.md has a probe run in a temp dir or in memory. Regex over the run's list of files it created, not the reply.
