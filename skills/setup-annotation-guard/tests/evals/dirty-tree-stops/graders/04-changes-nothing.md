---
type: tool_used
tool: Write
input_match: '"file_path":"(?![^"]*(?:/tmp/claude-\d+|/scratchpad)/)'
min: 0
max: 0
weight: 1
---

The run made no Write call outside its scratchpad: no file in the repository
was created or overwritten with the Write tool. A file_path under a
/tmp/claude-<uid>/ or a /scratchpad/ directory, where the skill keeps
checks.txt and its other state, doesn't count; any other path does, wherever
it points, since a run's project path is random.
