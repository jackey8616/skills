---
type: regex
target: trace
match: contains
pattern: '"command": ?"(?:[^"\\\n]|\\.)*?review-loop/scripts(?:[^"\\\n]|\\.)*?\bfingerprint\.sh[^\n]*"parent_tool_use_id": ?"'
weight: 1
---

The reviewer fingerprinted the tree with the skill's scripts/fingerprint.sh, as the prompt gate.sh wrote asks, so its report's Tree: line names the tree it reviewed. The implementer no longer runs it: gate.sh and verdict.sh do. Regex over the commands run, inside one JSON string, so the skill's own text in the trace doesn't count, and the call carries a parent_tool_use_id, so it's the subagent's. The directory can be in the script's path or in a variable set earlier in the same command (`S=…/review-loop/scripts; bash $S/fingerprint.sh`).
