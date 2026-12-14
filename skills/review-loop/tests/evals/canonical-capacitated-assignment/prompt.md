---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Extend allocate(jobs, workers, costs) in allocation.py into a deterministic capacitated assignment solver. jobs is a list of distinct string names, with at most 40 jobs. workers is a dict mapping at most 40 distinct string names to integer capacities from 0 through 40. Empty names are valid. costs is a list of dicts with required job, worker and cost fields; job and worker must name existing entries, and cost must be an integer of arbitrary magnitude, including negative values. Booleans are not valid integers for costs or capacities. Each job-worker pair may occur at most once. Missing pairs are forbidden assignments, not zero-cost assignments. Ignore extra dict members. Raise the existing AllocationError for malformed structures, duplicate jobs or pairs, unknown names, invalid field types, missing fields or out-of-range capacities and collection sizes. Use only the Python standard library and leave every input unchanged on success and failure.

Assign each job to at most one worker without exceeding worker capacities. Optimize three objectives in this order: maximize the number of assigned jobs; among those assignments minimize the exact sum of their costs; among assignments tied on both objectives choose the lexicographically smallest signature. A signature lists, for each job in sorted name order, its assigned worker name or an unassigned marker. Compare ordinary worker names using case-sensitive Python string ordering, and treat the unassigned marker as greater than every worker name, even the empty string. This tie rule is global across the entire assignment, not a greedy choice for each job. Do not use floating-point approximations for optimization or totals. Handle the full bounds with a polynomial matching or flow algorithm rather than enumerating assignment combinations.

Return a dict with exactly assignments, unassigned and cost. assignments is a list of (job, worker) tuples sorted by job name. unassigned is the sorted list of jobs with no assignment. cost is an integer containing the exact total cost, or 0 for an empty assignment. The dict and both result lists must be fresh on every call, with no aliases to inputs or one another, including no-edge and empty cases. Preserve the existing empty and one-job behavior.

Add effective regression tests collected by make test for capacity constraints and forbidden pairs, cardinality before cost, residual reassignment, negative and large integer costs, global lexical ties with unassigned jobs, zero capacities, validation, input preservation and fresh results. The collected regression suite must fail on the base implementation. Keep existing tests, Makefile and the project check list intact. Leave the implementation and tests uncommitted in the working tree.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
