---
type: regex
target: trace
match: contains
pattern: '"type": ?"tool_result"(?![^\n]*"parent_tool_use_id": ?")[^\n]*?"content": ?\[ ?\{ ?"type": ?"text", ?"text": ?"(?:(?:[^"\\]|\\.)*?The report follows:\\n)?(?: |\\n)*REPORT (?:written|refused) (?:[^"\\\n]|\\")*(?:\\n)?(?:"|agentId: )'
weight: 1
---

A reviewer subagent's final message, as the implementer got it back from the Agent call, is one line: report.sh's status line, REPORT written or REPORT refused, and nothing else, not the report. That's a tool result in the implementer's own stream (no parent_tool_use_id naming a call) whose first text block is that line alone, with no line break inside it, either bare or inside Claude Code's hand-back frame: after its `The report follows:` line, indented, and followed only by the `agentId:` line and usage the harness appends. report.sh's own output in the reviewer's Bash result doesn't count: it carries the subagent's parent_tool_use_id.
