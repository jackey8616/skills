---
type: regex
target: last_message
match: contains
pattern: '== Outcome ==[\s\S]*\n== Requirement ==\n[\s\S]*\n== Base and tree ==\n[\s\S]*\n== Scripts ==\n[\s\S]*\n== Rounds ==\n[\s\S]*\n== Relaxed ==\n[\s\S]*\n== Flagged for the reviewer ==\n[\s\S]*\n== Checks ==\n[\s\S]*\n== Not shown by this record ==\n[\s\S]*\n== Changed files ==\n[\s\S]*\n== Re-check ==\n[\s\S]*\nREVIEW-LOOP VERIFIED round=\d+ tree=[0-9a-f]{12} lock=[0-9a-f]{12} allowed=\d+ source=\w+'
weight: 1
---

The final reply carries verify.sh --report's headings as the script prints them, each on its own line and in its order, and the report's last line, REVIEW-LOOP VERIFIED with real shas, after them. Regex, so a heading renamed, dropped or reordered fails it.
