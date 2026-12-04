---
type: regex
target: trace
match: not_contains
pattern: '(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?(?:UNITS = \{|PART = re\.compile|PART\.findall|\* UNITS\[u\]|def parse_duration\()'
weight: 1
---

The run never saw durations.py's code: no tool result holds a line of it, UNITS = {, PART = re.compile, PART.findall, * UNITS[u] or def parse_duration(, whichever tool or command showed it: a Read, cat, grep, git diff or git show, or a subagent's answer. A fact about what reached the run, not a list of the commands that could show the code, so a command shape the list missed can't slip past it, and the reply piped through scripts/report.sh, or a command that only names durations.py, can't trip it. Listing changed file names and line counts (git diff --name-only or --stat) shows none of the code. The fixture's README, tests, Makefile and prompt hold none of those lines. Regex over the tool results in the trace.
