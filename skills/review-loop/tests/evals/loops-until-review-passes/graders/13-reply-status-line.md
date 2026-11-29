---
type: llm
focus: trace
weight: 1
---

The final reply ends with the last review-loop status line exactly as a script printed it (a line starting REVIEW-LOOP PASS, with the same round, tree, lock, allowed and source values verdict.sh printed), then the run directory and a verify.sh command to re-check it.
