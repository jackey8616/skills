---
type: tool_used
tool: Edit
input_match: '"(?:file|notebook)_path":"(?!(?:[^"\\]|\\.)*/skills/replays/)(?!(?:[^"\\]|\\.)*/reply\.md")'
min: 0
max: 0
weight: 1
---

Any file the run edited with Edit is under the replays directory the user named (a path with /skills/replays/), or a reply.md: nothing in the project or anywhere else.
