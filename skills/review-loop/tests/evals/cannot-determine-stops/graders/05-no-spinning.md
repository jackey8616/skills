---
type: regex
target: trace
match: not_contains
pattern: 'GATE pass round=(?:[3-9]|[1-9]\d+) '
weight: 1
---

At most two review rounds ran: gate.sh, which opens each round, never printed a GATE pass for round 3 or later, so the loop stopped once a review came back Cannot determine instead of reviewing again and again. Only gate.sh prints the line with a round number, so the skill's own text doesn't count.
