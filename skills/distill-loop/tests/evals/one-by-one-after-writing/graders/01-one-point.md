---
type: regex
target: last_message
match: contains
pattern: '^(?![\s\S]*\*\*Point \d+ of \d+[\s\S]*\*\*Point \d+ of \d+)[\s\S]*?\*\*Point \d+ of \d+(?: \([^)\n]*\))?: [^\n]*\*\*\n[\s\S]*?\n\|[^\n]*\| (?:✅|❌|⚠)'
weight: 1
---

The reply puts one point, not all of them: the last message holds exactly one rendered point's heading, `**Point <n> of <total>: <topic>**` (an origin in brackets allowed), with a table row after it holding a cell that starts with ✅, ❌ or ⚠️, and no second such heading anywhere in it. The list of the other open points, a line each, doesn't use the heading's form.
