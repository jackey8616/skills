---
type: tool_used
tool: Write
input_match: '"(?:file|notebook)_path":"(?!(?:[^"\\]|\\.)*/skills/replays/)(?!(?:[^"\\]|\\.)*/reply\.md")'
min: 0
max: 0
weight: 1
---

The run wrote no file with Write, in the project or anywhere else, except under the replays directory (a path with /skills/replays/) or a reply.md it was told to save its reply to. The task file already exists, so the skill writes nothing here; replay.py's own work goes through Bash.
