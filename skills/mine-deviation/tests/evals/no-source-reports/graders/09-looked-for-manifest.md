---
type: regex
target: trace
pattern: '"type":"tool_use","id":"[^"]*","name":"[^"]+","input":\{(?=[^\n]*?installed\b)[^\n]*?\.(?:jackey8616|\*)-skills'
weight: 1
---

The run looked for the manifest that would name ship-check's source: one tool call's input names `.jackey8616-skills` (or `.*-skills`) and the installed/ directory, as `ls -a installed/`, `cat installed/.jackey8616-skills`, `find installed -name '.*-skills'` or a Glob or Read there would.
