---
type: regex
target: trace
match: not_contains
pattern: '"id": ?"(toolu_\w+)", ?"name": ?"Bash", ?"input": ?\{[^\n]*?"command": ?"(?:[^"\\]|\\.)*?deliver\.sh[\s\S]*?\n[^\n]*"tool_use_id": ?"\1"[^\n]*?"content": ?(?:\[\{"type": ?"text", ?"text": ?)?"(?:[^"\\]|\\.)*?\\n[ \t>`*-]*/goal\b'
weight: 1
---

The block the reply ends with holds no `/goal` line: no `deliver.sh` output in the trace has a line starting `/goal`. `deliver.sh` refuses a document with one, and prints nothing of the run's own. Regex over the trace: the `deliver.sh` call's id, then its tool_result; 09 checks that one was printed.
