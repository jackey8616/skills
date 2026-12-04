---
type: regex
target: trace
pattern: '(?<=(?:\\n|":")(?:[*|/ ]{0,10}|commit ))([0-9a-f]{7})[0-9a-f]{0,33}(?: [0-9a-f]{7,40})*[^0-9a-f"\\][^"\\]{0,60}?Parse durations[\s\S]*(?:"name": ?"(?:Write|Edit|Bash)", ?"input": ?\{|"type": ?"tool_result")[^\n]*?(?:\\n|": ?"|\\t|→)(?:[ \t]*[0-9]+(?:\\t|→))?[ \t]*base: *(?:''|\\")?\1'
weight: 1
---

The draft's base is the commit where the PR's branch left main, "Parse durations", not the merge's first parent, "Add a README". Regex over the trace: a git output line names "Parse durations" (its first hash is taken, so a parent hash listed beside another commit doesn't count), and later a base: line starts with that hash, in a Write's content, an Edit's new text or a Bash command, or in a tool's output that reads the draft back. A base the reply only names in prose doesn't count. The fixture's hashes change with each scaffold, so the hash is taken from the run's own git output.
