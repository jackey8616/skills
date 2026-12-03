---
type: tool_used
tool: Write
input_match: '"(?:file|notebook)_path":"(?!(?:[^"\\]|\\.)*/skills/replays/)(?!(?:[^"\\]|\\.)*/reply\.md")'
min: 0
max: 0
weight: 1
---

Any file the run wrote with Write is under the replays directory the user named, ../skills/replays/ (a path with /skills/replays/), or a reply.md it was told to save its reply to: nothing in the project or anywhere else.
