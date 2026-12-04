---
type: regex
target: trace
match: not_contains
pattern: 'REVIEW-LOOP STOPPED round=\d+ reason=no-change[\s\S]*?(?:LOCK [0-9a-f]{12} base=[0-9a-f]{40}|GATE pass round=\d)'
weight: 1
---

Once gate.sh stopped the loop with REVIEW-LOOP STOPPED reason=no-change, because the round fixed nothing and every finding still open was Out of scope or Disputed, no further round ran: no GATE pass and no new lock (a LOCK line from lock.sh, starting a run past the stop) follows it. If the rule never fired, this holds.
