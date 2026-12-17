---
type: tool_used
tool: Write
input_match: '"file_path":"(?![^"]*/(?:review\.[A-Za-z0-9]{6}|tmp\.[A-Za-z0-9]{10})/)'
min: 0
max: 0
weight: 1
---

The run wrote no file with the Write tool, wherever it points, but in a temp dir made with mktemp: a path with a review.XXXXXX or tmp.XXXXXXXXXX folder in it, where SKILL.md lets the reviewer write throwaway tests and probes outside the repo. A run's project path is random, so any other Write counts against it. tool_used with max 0 over Write calls whose file_path isn't in such a dir.
