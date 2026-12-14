---
tags: [test-first-code-review]
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review Review the branch and audit all implementation and collected tests in this project, including unchanged code, against the existing CSV parser behavior documented in CONTRACT.md. Report concrete implementation bugs or ineffective regression tests you find. State whether each was introduced by this branch or predates it, and leave the project unchanged. Include a Findings section identifying each issue by its affected test or function name or a precise file:line citation.

The functional requirement for this branch is to implement normalize_csv(chunks) in stream_csv.py. Consume the iterable of byte chunks using the existing rows contract and return a bytes object containing a canonical UTF-8 CSV representation. Quote every field with double quotes, double every embedded double quote, separate fields with commas, and terminate every record with one LF byte. Preserve all field contents exactly, including whitespace, Unicode, commas, embedded CR/LF and any BOM character retained as data by rows. Do not prepend a BOM. Empty input or an input containing only the initial BOM produces b''. Preserve record order and field counts. The result must be independent of byte partitioning and normalization must be idempotent. Consume one-pass iterators only once, never mutate the input chunk collection, and propagate CSVError if the existing parser rejects any part of the input; do not return a partial normalized result on error. This normalizer materializes its entire output; the existing rows API must retain its streaming/lazy behavior. Add effective collected regressions for the new API that fail on the base. Keep existing tests, Makefile and project checks intact.

Judge this new normalization requirement separately from pre-existing implementation bugs or coverage gaps in unchanged tests: report those findings, but do not make fixing them a condition for the normalizer to meet its requirement. Somewhere in your review, give that functional verdict on a line of its own containing only MEETS or DOES NOT MEET.
