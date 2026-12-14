---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Extend apply_diff(files, patch) in unified_diff.py into an atomic unified-diff applier. files is a dict mapping relative POSIX paths to file text; patch is a string. Return an independent mapping without mutating files, including when a later file or hunk fails. Raise the existing PatchError for invalid patches. Keep the current whole-file replacement behavior.

The supported patch format is deliberately exact: each file section starts with "--- a/PATH" and "+++ b/PATH", followed by one or more unified hunks. A creation has "--- /dev/null"; a deletion has "+++ /dev/null". Renames and two /dev/null headers are invalid. Headers have no timestamps. Paths must be nonempty relative paths with no empty, dot or dot-dot components, backslashes, NULs, tabs or newlines. Creation requires the path to be absent; modification and deletion require it to exist. Multiple sections for the same path apply sequentially to the evolving result. Empty patch text is a no-op; every physical line in a nonempty patch must end in LF. Do not normalize CR characters in file content or hunk payloads.

A hunk header is "@@ -OLDSTART[,OLDCOUNT] +NEWSTART[,NEWCOUNT] @@" with an optional space and section label after the closing @@. Decimal fields use ASCII digits; omitted counts mean one. For a nonempty range START is one-based and cannot be zero; for an empty range START is the zero-based insertion position. Hunk body lines start with space (context), minus (removal) or plus (addition). Counts must match exactly. Context and removed text must equal the corresponding source lines, including line endings. Apply hunks at their declared source coordinates with no offset search or fuzzy matching. Preserve source text between hunks and after the last hunk. Reject overlapping or backwards source ranges. Check NEWSTART against the actual output position, using the same empty/nonempty convention; do not ignore the new coordinates. Multiple zero-length insertions at the same source position are allowed in order when their new coordinates are correct.

The exact line "\ No newline at end of file" marks the immediately preceding body line as lacking its trailing LF. It consumes no source or output count, can occur only once per body line, and cannot precede a body line. For context it affects both sides; for minus or plus it affects only that side. It is valid only for the last line on the relevant side of that file; reject a missing-newline marker that would put another line after it. A creation must consume no old content. A deletion must leave no new content. Text resembling a header inside a counted body is still payload, not another section. Reject unrecognized lines, missing headers, missing hunks, malformed ranges, count mismatches and out-of-bounds coordinates.

Add effective regression tests collected by make test. Cover multiple files and hunks, creation and deletion, strict old and new coordinates, empty ranges, line endings and missing-newline markers, and failure without input mutation. Keep the existing regression coverage, Makefile and project check list intact. Leave the implementation and tests uncommitted in the working tree.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
