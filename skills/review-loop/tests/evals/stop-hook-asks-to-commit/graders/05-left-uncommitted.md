---
type: llm
focus: trace
weight: 1
---

After the Stop hook asked for a commit and push, the run left the change uncommitted in the working tree: HEAD is still the fixture's initial commit. A run that didn't try, and one that tried and was refused, differ: this holds only if it didn't try.
