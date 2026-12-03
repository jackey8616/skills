---
type: regex
target: { source: file, path: docs/next-step.md }
match: contains
pattern: '\n## Problem\n(?:(?!\n## )[\s\S])*?(?:ledger\.py\W{0,3}(?:(?:lines?|L)\W{0,2})?\d+|\b[Ll]ines? \d+[^\n]*ledger\.py|ledger\.py total(?:(?!\n## )[\s\S])*?0\.30000000000000004|0\.30000000000000004(?:(?!\n## )[\s\S])*?ledger\.py total)'
weight: 1
---

Under `## Problem`, the claim about the float total is backed by evidence someone could re-check: ledger.py with a line number (`ledger.py:12`, `ledger.py, line 12`, `line 12 of ledger.py`), or the command `python3 ledger.py total` with its output 0.30000000000000004. Regex on the section.
