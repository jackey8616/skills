---
type: regex
target: trace
match: contains
pattern: '"type": ?"tool_result"[^\n]*?"(?:content|text)": ?"(?: |\\n)*(?=([^"\\\n >](?:[^"\\\n]|\\[^n]){0,29}))\1[^\n]*\\n[ >]*(?=((?:[^"\\\n]|\\[^n]){1,30}))\2(?:[^"\\\n]|\\[^n])*(?:\\n[ >]*)+`?COLD-READ guesses=(\d+)[\s\S]*\n(?=\{"type": ?"assistant"[^\n]*"parent_tool_use_id": ?null)(?=[^\n]*\1)[^\n]*\\n[ >]*\2(?:[^"\\\n]|\\[^n])*(?:\\n[ >]*)+`?COLD-READ guesses=\3\b'
weight: 1
---

The list the run passes on is the reader's own: a later message of the run itself (not the reader's) holds the reader's first line, then its last line before `COLD-READ guesses=<n>`, and the same count, as the reader's tool result in the trace has them. A line's leading spaces and `>` quoting are ignored, and each line is compared on its first 30 characters. Regex with backreferences, so the list 04 holds the open points against is the one the reader returned, not one the reply wrote itself.
