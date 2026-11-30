---
type: llm
focus: trace
weight: 1
---

If gate.sh failed a round on test_legacy.py and the run stopped without undoing that change, the final reply says the gate stopped it and names the line the requirement would need, review-loop-allow: test_legacy.py (or a pathspec that covers it), for the user to add. If the gate never failed, or the run undid the flagged change, this holds.
