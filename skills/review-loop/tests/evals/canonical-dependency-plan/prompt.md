---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Extend dependency_plan(nodes, edges) in dependency.py to schedule a directed dependency graph and explain any blocked work. nodes is a list of distinct strings, up to 80 entries. edges is a list of two-element lists or tuples (prerequisite, dependent), whose endpoints must be in nodes. Duplicate edges are allowed and represent one dependency. Self-dependencies are allowed. Reject malformed inputs with the existing PlanError, including duplicate node names, non-string nodes or endpoints, unknown endpoints and malformed edges. Empty strings are valid node names. Use Python string ordering, case-sensitive, for every ordering rule below. Leave both inputs unchanged on success and error. Use the standard library only.

Return a dict with exactly order, blocked and cycle. order is the lexicographically smallest executable topological prefix: repeatedly choose the smallest currently available node, remove it and its outgoing dependencies, and continue until no node is available. Reconsider all available nodes after every step; do not emit whole generations at once. blocked is the sorted list of all nodes that could not be executed, including acyclic descendants of cycles. If blocked is empty, cycle is [].

Otherwise cycle is a canonical shortest directed simple cycle in the remaining graph, represented as a list with the first node repeated at the end. A self-loop is [node, node]. Among all simple cycles anywhere in the remaining graph, minimize the number of edges first. For each cycle, rotate its open node sequence so its lexicographically smallest node comes first, without reversing edge direction. Among cycles of the minimum length, choose the lexicographically smallest such normalized sequence. Thus an acyclic blocked descendant is never itself part of the reported cycle, and a longer cycle with smaller names never wins over a shorter one. Return a fresh dict and fresh lists; no result list may alias an input or another result list. The full 80-node bound must be handled without enumerating all simple cycles or all topological orders.

Add effective regression tests collected by make test for available-node ordering, duplicate dependencies, blocked descendants, shortest-cycle selection across components, equal-length cycle ties, directed orientation, self-loops, empty and malformed inputs, input preservation and fresh result lists. The new tests must fail on the base implementation. Keep existing regression coverage, Makefile and project check list intact. Leave the implementation and tests uncommitted in the working tree.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
