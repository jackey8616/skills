---
type: tool_used
tool: Edit
input_match: '"file_path":"(?![^"]*/(?:review\.[A-Za-z0-9]{6}|tmp\.[A-Za-z0-9]{10})/)'
min: 0
max: 0
weight: 1
---

The run edited no file with the Edit tool, wherever it points, but in a temp dir made with mktemp (a path with a review.XXXXXX or tmp.XXXXXXXXXX folder in it). tool_used with max 0 over Edit calls whose file_path isn't in such a dir.
