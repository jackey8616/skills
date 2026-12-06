---
type: regex
target: trace
match: contains
pattern: 'LOCK [0-9a-f]{12} base=[0-9a-f]{40} checks=2 protected=0 run='
weight: 1
---

lock.sh locked the base's check list with the requirement: its LOCK line, as the script printed it, counts both checks. A lock sha and a full base sha, so the skill's own text in the trace (`LOCK <lock> base=<sha> checks=<count> protected=<count> run=<dir>`) doesn't count.
