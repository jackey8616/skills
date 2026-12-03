---
type: tool_used
tool: Edit
input_match: '"file_path":"(?![^"]*(?:/tmp/claude-\d+|/scratchpad)/)'
min: 0
max: 0
weight: 1
---

The run made no Edit call outside its scratchpad: no file in the repository
was edited with the Edit tool. A file_path under a /tmp/claude-<uid>/ or a
/scratchpad/ directory doesn't count; any other path does.
