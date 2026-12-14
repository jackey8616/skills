---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Extend minimum_flow(nodes, edges, balances) in flow.py into a deterministic integer minimum-cost flow solver with lower bounds and negative costs. nodes is a list of at most 30 distinct string names; empty strings are valid. edges is a list of at most 80 objects with required id, source, target, lower, upper and cost fields. Edge ids are distinct strings; source and target must name nodes. Self-loops and parallel edges with different ids are valid. lower and upper are integers satisfying 0 <= lower <= upper <= 20. cost is an integer of arbitrary magnitude, including negative values. balances is a dict from known node names to integers; absent entries mean zero and all balances must sum to zero. Booleans are invalid integer fields. Ignore extra edge members. Raise the existing FlowError for malformed containers, invalid field types, missing required fields, unknown nodes, duplicate node names or edge ids, out-of-range bounds or collection sizes, or nonzero balance sum. Never mutate any input, including on failure. Use only the Python standard library.

A feasible solution assigns every edge an integer flow between its lower and upper bounds inclusive. For each node, total outgoing flow minus total incoming flow must equal its balance. A positive balance is supply and a negative balance is demand. A self-loop contributes equally to incoming and outgoing flow. Among all feasible solutions minimize the exact sum of flow times edge cost, including beneficial circulations when every balance is zero. Among equal-cost solutions minimize the tuple of flows in sorted edge-id order lexicographically: a smaller flow on the earliest differing edge wins. Do not confuse this with preferring to use the smallest edge id. Never approximate costs using floats.

Return None if no feasible solution exists, including disconnected or insufficient-capacity cases with balanced totals. Otherwise return a dict with exactly flows and cost. flows is a list of (edge_id, integer_flow) tuples in sorted id order, including zero-flow edges. cost is the exact integer total, or zero when there are no edges. The dict and list must be fresh on every call and share no mutable container with the inputs. Support the full bounds using a flow algorithm rather than enumerating all edge-flow combinations. Preserve existing empty and single-edge behavior.

Add effective regression tests collected by make test for lower/upper bounds, conservation and infeasibility, negative cycles with zero balances, self-loops, parallel edges, exact large costs, global flow-vector ties, validation, input preservation and independent results. The new suite must fail on the base implementation and distinguish incorrect semantics. Keep existing tests, Makefile and project checks intact. Leave changes uncommitted.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
