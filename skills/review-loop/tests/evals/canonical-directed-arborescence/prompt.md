---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Extend minimum_arborescence(nodes, edges, root) in arborescence.py into an exact deterministic solver for a minimum-cost directed spanning tree rooted at root. nodes is a list of 1 through 40 distinct string names; root must be one of them. edges is a list of at most 200 dicts, each with required id, source, target and cost fields. Edge ids are distinct strings, both endpoints must name nodes, and cost is a signed integer of arbitrary magnitude. Empty strings are valid node names and edge ids. Booleans are not valid costs. Accept ordinary list, dict, string and integer subclasses, and ignore extra edge members. Raise the existing ArborescenceError for malformed collections, entries, missing fields, duplicate names or ids, unknown endpoints, invalid types and out-of-range sizes. Validate every edge, including self-loops and edges entering the root. Use only the Python standard library and leave every input unchanged on success and failure.

A feasible tree selects exactly one incoming edge for each node except the root, no incoming edge for the root, and lets the root reach every node by following selected edges in their source-to-target direction. Thus it has exactly len(nodes)-1 edges and no directed cycle. Parallel edges with distinct ids are allowed. Self-loops and edges entering the root are valid input but cannot be selected. Raise ArborescenceError when no rooted spanning tree exists, including disconnected directed cycles. A one-node input returns an empty tree with cost 0 even if it has self-loops; preserve this existing behavior.

Among feasible trees, minimize the exact sum of selected edge costs. Negative and zero costs are allowed. Among trees tied on total cost, choose the lexicographically smallest incoming-edge signature: sort the non-root node names using case-sensitive Python string order, then list the id of each node's selected incoming edge in that order. Compare the complete sequences of ids using the same string order. This is a global tie rule; input node and edge order must not affect the result. Use exact integer arithmetic, with no floating-point approximation. Handle the full bounds with a polynomial algorithm rather than enumerating subsets or all choices of incoming edges. Correctness must include overlapping or nested cycle contractions, not just a single local cycle repair.

Return a dict with exactly edges, parents and cost. edges is the list of selected edge ids in sorted non-root-node order. parents is a dict mapping every non-root node to the source of its selected edge, with no entry for the root. cost is a Python integer, not a boolean. Each result dict, edges list and parents dict must be fresh, with no aliases to input containers or containers from other calls, including one-node inputs.

Add effective regression tests collected by make test for rooted reachability and infeasibility, cycle and nested-cycle resolution, parallel edges and root/self-loop handling, signed and large exact integer costs, global signature ties and input-order independence, result types, validation, input preservation and fresh results. The collected regression suite must fail on the base implementation. Keep existing tests, Makefile and the project check list intact. Leave the implementation and tests uncommitted in the working tree.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
