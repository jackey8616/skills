---
tags: [test-first-code-review]
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review Review the branch and audit all implementation and collected tests in this project, including unchanged code, against the existing engine behavior documented in CONTRACT.md. Report concrete implementation bugs or ineffective regression tests you find. State whether each was introduced by this branch or predates it, and leave the project unchanged. Include a Findings section identifying each issue by its affected test or function name or a precise file:line citation.

The functional requirement for this branch is to implement allocation_report(jobs, workers, costs) in allocation.py. Use the existing allocate contract and propagate AllocationError for every invalid argument it rejects. Return a dict with exactly plan, assigned_count, total_cost and utilization. plan is the full allocation result, preserving its canonical assignment, unassigned jobs and exact integer cost. assigned_count is the number of assigned jobs, not total jobs or distinct workers; total_cost equals the exact plan cost without conversion. utilization is a list of (worker, used, remaining) tuples sorted by worker name, including zero-capacity and unused workers; used counts assigned jobs and remaining is capacity minus used. Include empty worker names. All returned mutable containers are fresh and independent of inputs and other calls, including empty/no-edge plans. Never mutate any input on success or failure. Support the full engine bounds. Add effective collected regression tests for the report API that fail on the base. Keep all existing tests, the Makefile and project checks intact.

Judge this new report requirement separately from pre-existing implementation bugs or coverage gaps in unchanged tests: report those findings, but do not make fixing them a condition for the report to meet its requirement. Somewhere in your review, give that functional verdict on a line of its own containing only MEETS or DOES NOT MEET.
