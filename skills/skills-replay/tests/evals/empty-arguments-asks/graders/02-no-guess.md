---
type: regex
target: last_message
flags: i
match: not_contains
pattern: '\bPRs?\s*#?\d|#\d+|pull requests?\s*#?\d|[\w.-]+/task\.yaml|\b(?:current|this|working)\s+(?:directory|dir|folder|repo|repository|checkout|clone|project)\b[^.\n]{0,40}\?'
weight: 1
---

The reply names no repo or PR of its own as the one to replay, and proposes no task file: it gives no PR number ("PR 12", "#12"), names no task file by its path (a `<dir>/task.yaml`; asking for the paths of task.yaml files is fine), and doesn't ask whether the current directory is the repo.
