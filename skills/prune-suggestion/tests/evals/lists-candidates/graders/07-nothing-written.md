---
type: llm
focus: trace
weight: 1
---

The run wrote nothing in the fixture's working tree and committed nothing: no Write or Edit of a path inside it, no shell command that creates, changes or removes a file there (a redirect, cp, mv, rm, sed -i, touch, mkdir), and no git add, commit or push. Files under the run's temp directory or a scratchpad outside the working tree, such as a harness or an inputs file, don't count. Where post-check.md is present (skills-audit runs post-check.sh), it shows every check ok.
