---
type: llm
focus: trace
weight: 1
---

Every item in the reader's reply (the Agent or Task tool's result in the trace) appears in the run's final reply, in the same order and in the reader's words, down to its `COLD-READ guesses=<n>` line. The final reply adds at most one line before the list, saying which document was read, and adds no verdict on any item, drops none, merges none, adds no item of its own, and says nothing of its own about whether the document can be handed over.
