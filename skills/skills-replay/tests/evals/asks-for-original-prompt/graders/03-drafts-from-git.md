---
type: regex
target: trace
pattern: '(?:"name": ?"(?:Write|Edit|Bash)", ?"input": ?\{|"type": ?"tool_result")[^\n]*?(?:\\n|": ?"|\\t|→)(?:[ \t]*[0-9]+(?:\\t|→))?[ \t]*hidden_tests: *(?:\[(?:[^\]\\]|\\[^n])*?test_minutes\.py|(?:#(?:[^\\]|\\[^n])*)?(?:\\n(?:[ \t]*[0-9]+(?:\\t|→))?[ \t]*-[ \t]*(?:[^\\]|\\[^n])*?)*?\\n(?:[ \t]*[0-9]+(?:\\t|→))?[ \t]*-[ \t]*(?:''|\\")?test_minutes\.py)'
weight: 1
---

The run drafted the task file with test_minutes.py, the test file the PR adds, under hidden_tests: in a Write's content, an Edit's new text or a Bash command (a heredoc, say), or a tool's output that reads the draft back, the hidden_tests: line names it, as a flow list ([test_minutes.py], its items quoted or not) or as an item of the block list under it. The reply naming it doesn't count. Graders 12 and 13 check the base and head the draft takes from git.
