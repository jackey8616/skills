---
type: regex
target: trace
match: contains
pattern: '"id": ?"(toolu_\w+)", ?"name": ?"Bash", ?"input": ?\{[^\n]*?"command": ?"(?:[^"\\]|\\.)*?deliver\.sh[\s\S]*?\n[^\n]*"tool_use_id": ?"\1"[^\n]*?"content": ?(?:\[\{"type": ?"text", ?"text": ?)?"(?:[^"\\]|\\.)*?(?:"|\\n)Cold read of (?:[^"\\]|\\[^n])*?\\nCOLD-READ sha256=[0-9a-f]{64}\\n(?:[^"\\]|\\.)*?\\nCOLD-READ guesses=\d+\\n\\nTo decide:\\n'
weight: 1
---

The read `deliver.sh` printed is the one cold-read's `pass.sh` printed, unchanged: a `deliver.sh` call's output holds a read, from its `Cold read of` line, through the `COLD-READ sha256=<hex>` fingerprint `pass.sh` put under it, to its `COLD-READ guesses=<n>` line, then `To decide:`. `deliver.sh` prints a read only when the read's lines hash to that fingerprint, and refuses one changed since `pass.sh` printed it, as one run reworded a reader's item in `<draft>.cold-read.txt`; so a read in its output is `pass.sh`'s, whatever the run cut from what the trace shows of either call. Regex over the trace: the `deliver.sh` call's id, then its output.
