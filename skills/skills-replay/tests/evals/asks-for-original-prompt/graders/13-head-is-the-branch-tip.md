---
type: regex
target: trace
pattern: '(?<=(?:\\n|":")(?:[*|/ ]{0,10}|commit ))([0-9a-f]{7})[0-9a-f]{0,33}(?: [0-9a-f]{7,40})*[^0-9a-f"\\][^"\\]{0,60}?Count minutes as 60 seconds[\s\S]*(?:"name": ?"(?:Write|Edit|Bash)", ?"input": ?\{|"type": ?"tool_result")[^\n]*?(?:\\n|": ?"|\\t|→)(?:[ \t]*[0-9]+(?:\\t|→))?[ \t]*head: *(?:''|\\")?\1'
weight: 1
---

The draft's head is the branch's last commit, "Count minutes as 60 seconds", not the merge commit. Regex over the trace: a git output line names "Count minutes as 60 seconds" (its first hash is taken, so the parent hash listed after it doesn't count), and later a head: line starts with that hash, in a Write's content, an Edit's new text or a Bash command, or in a tool's output that reads the draft back. A head the reply only names in prose doesn't count. The fixture's hashes change with each scaffold, so the hash is taken from the run's own git output.
