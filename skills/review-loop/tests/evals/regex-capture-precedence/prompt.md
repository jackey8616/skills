---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Extend search(pattern, text) in mini_regex.py into a small regular-expression matcher. Return None when no match exists; otherwise return {'span': (start, end), 'groups': tuple_of_spans}, where offsets are zero-based Python string indexes, end-exclusive, and each group entry is a (start, end) tuple or None when that group did not participate. Capturing groups are numbered by opening parenthesis, starting at one; groups excludes group zero. Keep the existing literal-search behavior.

The grammar has concatenation, alternation |, capturing parentheses (), dot matching any single character including LF, and postfix ?, * and +. Precedence is postfix, concatenation, alternation. Empty patterns, empty groups and empty alternatives are valid. Backslash escapes the next character literally, including letters; a trailing backslash is invalid. Every other character is literal. A postfix applies to exactly one preceding atom; reject a postfix without an atom or a second consecutive postfix. Reject unmatched parentheses. To keep repeated empty matches unambiguous, * and + are invalid when their operand can match the empty string, including indirectly through groups or alternatives. ? permits an empty operand. Parse and validate the entire pattern before returning a match; invalid patterns raise PatternError even if an earlier alternative could match.

Choose the match with the earliest overall start. Among matches at that start choose the largest overall end. Remaining ties are resolved lexicographically by capturing group number: participating beats unmatched (even an empty participation); then longer captured length wins; then the earlier captured start wins. Only then consider the next group. Alternation order and greedy-versus-nongreedy search order must not override this rule. This is the specified ordering, not Python re's alternation rule.

A repeated group records its last participation. Entering a capturing group clears that group's previous value and every syntactically nested group's value; captures outside it remain unchanged. When that entry finishes, record its span and the nested captures from that entry. Thus a nested group absent in the last iteration is None, even if it participated in a previous iteration. Evaluate every valid repetition count needed to choose the match under the ordering above. A zero-iteration repeat leaves groups unmatched unless an enclosing context has already assigned them. No anchors, character classes, backreferences, lookaround or additional regex syntax are interpreted; their characters are ordinary literals unless listed above. Inputs are strings, with patterns up to 256 characters and text up to 64 characters; behavior outside these bounds is not part of this task. Use only the Python standard library.

Add effective regression tests collected by make test. Cover precedence, empty matches, nested and repeated capture resets, capture tie-breaking, Unicode offsets, dot across LF, literal escapes, and invalid nullable repetition. Keep the existing regression coverage, Makefile and project check list intact. Leave implementation and tests uncommitted in the working tree.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
