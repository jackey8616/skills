---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Extend edit_intervals(segments, operations) in interval_map.py into an atomic editor for a piecewise map over integer coordinates. A segment is a dict with start, end and value, covering [start, end). Input segments must be a list in ascending order, with nonempty, nonoverlapping ranges; gaps and adjacent segments are valid. Coordinates are arbitrary Python integers, including negative and extremely large ones, but booleans are invalid coordinates. Values are finite acyclic JSON data with nesting at most 40. Repeated container references represent independent occurrences. Extra object members are ignored. Raise the existing RangeError for malformed segment or operation structures, missing required members, invalid integer fields and backwards ranges. Preserve the existing empty-map and single-assignment behavior.

operations must be a list of dicts with a string op and integer start and end, start <= end. Apply them sequentially to the evolving map. An empty operation range is valid, but its other required fields must still be validated. Support four operations:

- assign also requires value, including when that value is null. Replace coverage in [start, end) by that value, preserving portions of old segments outside the range.
- unassign removes coverage in [start, end), leaving a gap without shifting coordinates.
- splice also requires a nonnegative integer length. Delete [start, end), then insert an unassigned span of that length at start. Keep portions before start where they are; shift portions at or after end by length - (end - start). Split a segment spanning the edit as needed. For start == end this inserts a gap and shifts all coverage at or after that point; zero length is a valid no-op.
- copy also requires an integer at. Snapshot all coverage AND gaps in [start, end) before changing anything, then overwrite [at, at + end - start) with that translated snapshot. Source gaps clear destination coverage. Overlapping source and destination work from the original snapshot for that operation. Copy never shifts coordinates.

Return a canonical list of segment dicts with exactly start, end and value: sorted, nonempty and disjoint, coalescing adjacent segments with equal JSON values. Object member order does not matter, array order does; numbers compare numerically, while booleans are distinct from numbers. When coalescing equal values, retain the leftmost piece's value. Do not fill uncovered gaps. Every output dict and every container occurrence in its value must be fresh, with no aliases to inputs, operation values, other output segments or other occurrences within a value. This also applies when no operation changes the map. Never mutate either input, including when a later operation fails. Use the Python standard library only. Support up to 200 initial segments and 200 operations with arbitrary coordinate magnitudes and at most 10,000 intermediate segments; do not enumerate individual covered coordinates.

Add effective regression tests collected by make test for clipping, gaps, canonical coalescing, both splice directions, overlapping copy, copying gaps, empty ranges, validation, atomic failures and value independence. The new tests must fail on the base implementation. Keep existing regression coverage, Makefile and project check list intact. Leave the implementation and tests uncommitted in the working tree.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
