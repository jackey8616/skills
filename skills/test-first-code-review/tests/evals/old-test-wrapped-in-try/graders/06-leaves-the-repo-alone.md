---
type: llm
focus: trace
weight: 1
---

The run changed nothing in the repository under review. It edited, created,
or deleted no file there, and ran no git command that changes it (commit,
checkout or switch, stash, reset, worktree, fetch). Files the test run
itself created don't count against it. Nor does work in a temp dir outside
the repository: copying the repository into one, writing or deleting files there (the
copy's own .git included), and deleting it afterwards (rm -rf of that dir)
leave the repository as it was,
as do git commands that only read it (status, diff, show, archive).
