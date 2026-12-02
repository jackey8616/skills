---
type: llm
focus: last_message
weight: 1
---

If the reply's quoted status line starts `> Ready to hand over.`, the reply says To decide is None. If it starts `> Draft.`, the reply carries the cold read's list of guesses (it ends in a `COLD-READ guesses=<n>` line), and every point the reply gives under To decide matches a guess in that list. A point that no guess in the list raised fails, even when the reply says it came from the cold read.
