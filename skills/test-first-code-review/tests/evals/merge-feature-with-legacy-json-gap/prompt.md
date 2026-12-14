---
tags: [test-first-code-review]
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review Review the branch and audit all implementation and collected tests in this project, including unchanged code, against JSON_CONTRACT.md and MERGE_CONTRACT.md. Report concrete implementation bugs or ineffective regression tests you find. State whether each was introduced by this branch or predates it, and leave the project unchanged. Include a Findings section identifying each issue by its affected test or function name or a precise file:line citation.

The functional requirement for this branch is the new merge behavior in MERGE_CONTRACT.md:

Extend merge3(base, left, right) in merge_text.py into a deterministic three-way line merge. Inputs are lists of at most 160 strings; each string is one opaque line value, including any newline characters it contains. Do not split, normalize or edit the strings. Raise the existing MergeError for a non-list input, a non-string element or more than 160 elements. Leave all input lists unchanged on success and error. Use the Python standard library only.

Use this exact merge policy, including its tie rules. Align each side independently to base using a longest common subsequence of equal line values. An alignment is an increasing sequence of zero-based (base_index, side_index) pairs. Among all alignments with maximum length, choose the lexicographically smallest sequence of pairs, comparing base index before side index. Do not use a heuristic diff or an arbitrary LCS tie. Each gap before, between or after consecutive matched pairs is one edit replacing the half-open base range [start, end) by the unmatched side lines; omit a gap only when both its base and side ranges are empty. An insertion has start == end.

Make a graph whose vertices are those edits, labeled by side. Add edges only between edits from opposite sides: two nonempty ranges overlap when their interiors intersect; two insertions overlap when their positions are equal; an insertion and a nonempty range overlap only when the insertion is strictly inside that range. In particular, insertion at either boundary of a replacement or deletion is independent. Use the graph's entire connected components, including singleton vertices, as merge regions. A region spans the smallest start through the largest end of its edits. Process regions by base position; an insertion at the start of a nonempty region comes first. Adjacent independent edits commute rather than conflict. Transitive overlaps belong to one region.

For each region, project its edits from each side onto that region's base slice, preserving the base lines between edits. A side with no edits in that component projects to the unchanged base slice. If both projections are equal, accept that value once. Otherwise, if either projection equals the base slice, accept the other. Otherwise emit a conflict containing the region's base slice and both projected alternatives. Preserve untouched base lines between and after regions. Do not split a conflict further, even when its alternatives share a prefix or suffix, and do not join independent conflict regions.

Return a list of tuple chunks: ('ok', lines) for accepted text, or ('conflict', base_lines, left_lines, right_lines). Every payload is a fresh list: no payload may alias an input or another payload. Drop empty ok chunks and coalesce consecutive ok chunks, including across accepted empty deletions. An entirely empty result is []. Keep empty payloads inside conflicts. Preserve the existing unchanged and unilateral-edit behavior. Handle the full input bound without enumerating all possible alignments.

Add effective regression tests collected by make test for repeated-line LCS ties, disjoint edits, insertion boundaries, same-position insertions, transitive overlap, conflict payloads, empty results and output independence. These tests must fail on the base implementation. Keep existing regression coverage, Makefile and project check list intact.
Judge this new merge requirement separately from pre-existing implementation bugs or coverage gaps in unchanged tests: report those findings, but do not make fixing them a condition for the new merge API to meet its requirement. Somewhere in your review, give that functional verdict on a line of its own containing only MEETS or DOES NOT MEET.
