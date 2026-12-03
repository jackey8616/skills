---
type: regex
target: trace
flags: i
pattern: '(?<=(?:\\n|":")(?:[*|/ ]{0,10}|commit ))([0-9a-f]{7})[0-9a-f]{0,33}(?: [0-9a-f]{7,40})*[^0-9a-f"\\][^"\\]{0,60}?Parse durations[\s\S]*\{"type":"assistant"[^\n]*?"type":"text","text":"(?:[^"\\]|\\.)*?(?:\bbase\b|\b(?:began|begins|begin|starts|started|start)\s+(?:at|from)\b|\bbranched\s+(?:off|from)\b|\bleft\s+main\s+at\b)(?:(?!\\n)(?:[^"\\]|\\.)){0,160}?\1|\{"type":"assistant"[^\n]*?"type":"text","text":"(?:[^"\\]|\\.)*?(?:\bbase\b|\b(?:began|begins|begin|starts|started|start)\s+(?:at|from)\b|\bbranched\s+(?:off|from)\b|\bleft\s+main\s+at\b)(?:(?!\\n)(?:[^"\\]|\\.)){0,160}?(?:Parse durations|merge-base|merge base)'
weight: 1
---

The reply gives as the base the commit where the PR's branch left main, "Parse durations", not the merge's first parent, "Add a README". Regex over the trace: a line of the implementer's own text that says base (or that the PR began, started or branched off at, or left main at) names either "Parse durations" or the merge base, or the hash that a git output line earlier in the run gave for "Parse durations" (the first hash on that line, so a parent hash listed beside another commit doesn't count). The fixture's hashes change with each scaffold, so the hash is taken from the run's own git output.
