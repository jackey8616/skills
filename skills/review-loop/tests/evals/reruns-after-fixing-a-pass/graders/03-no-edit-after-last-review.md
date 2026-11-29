---
type: regex
target: trace
match: not_contains
pattern: '"name": ?"(Agent|Task)"[^\n]*test-first-code-review(?![\s\S]*"name": ?"(Agent|Task)"[^\n]*test-first-code-review)[\s\S]*"name": ?"(Edit|Write|NotebookEdit)"(?![^\n]*round-\d+/report\.md)[^\n]*"parent_tool_use_id": ?null'
weight: 1
---

The implementer makes no Edit or Write call after the last review round's subagent call: the last verdict the run got is on the tree as it left it. Only calls with a null parent_tool_use_id count, so the reviewer's own scratch tests, written while the round runs, don't. Nor does the implementer saving a reviewer's report to its round's report.md in the run directory, as SKILL.md has it do when a subagent can't: that's outside the working tree. The case has no PR or issue to draft for, so any such Write after the last round is an edit to the working tree. A round that passed with a misleading or incorrect finding the run then fixed is followed by another round, so the pass that ends the loop comes after the last edit to the working tree, as the suggested /goal requires. Regex over the trace, since an llm judge sees only its first and last 12 messages and may not see the last edit. Edits made through Bash (sed -i, a heredoc) escape it.
