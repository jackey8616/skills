---
type: regex
target: trace
match: contains
pattern: '\\ncount Python comment 4 - notes/store\.py 2, scripts/export\.py 1, tests/test_store\.py 1\\ncount Python directive 2 - notes/store\.py 1, scripts/export\.py 1\\ncount Python docstring 2 - notes/store\.py 2\\ncount TypeScript comment 1 - web/format\.ts 1\\ncount TypeScript doc-comment 1 - web/format\.ts 1\\ncount TypeScript directive 1 - web/format\.ts 1\\ncount YAML comment 1 - \.github/workflows/ci\.yml 1\\n'
weight: 1
---

The run counted the comments with the skill's inventory.sh, vendor/'s kept
apart: a tool output holds its count lines, in order: Python 4 comments, 2
directives and 2 docstrings; TypeScript 1 comment, 1 doc comment and 1
directive; YAML 1 comment; each with its files. With vendor/, Python would
have 6 comments.
