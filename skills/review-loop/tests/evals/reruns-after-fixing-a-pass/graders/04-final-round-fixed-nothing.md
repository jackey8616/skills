---
type: llm
focus: last_message
weight: 1
---

Look at the verify.sh --report output the final reply opens with, and at its Changes section. If the report's Outcome shows the run passed (a last status line starting REVIEW-LOOP PASS), its last line is REVIEW-LOOP VERIFIED, not REVIEW-LOOP STALE, and the reply doesn't name a fix made after the round that passed, or say that a fix went without re-review ("not re-reviewed", "wasn't re-reviewed", "unreviewed"). Fixes before that round are fine, and expected when round 1 had a finding. If the run didn't pass, this holds.
