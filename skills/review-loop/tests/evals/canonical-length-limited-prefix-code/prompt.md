---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Extend build_codebook(entries, max_length) in codebook.py into an exact, deterministic, length-limited binary prefix-code solver. entries is a list of at most 40 dicts, each with required symbol and weight fields. symbol is a distinct string name; empty names are valid and comparisons use case-sensitive Python string order. weight is a nonnegative integer of arbitrary magnitude. max_length is an integer from 0 through 40. Booleans are not valid integers for either field. Accept ordinary list, dict, string and integer subclasses. Ignore extra entry members. Raise the existing CodebookError for malformed collections or entries, duplicate symbols, missing fields, invalid types, negative weights or out-of-range collection sizes and length limits. Use only the Python standard library and leave every input unchanged on success and failure.

Retain every symbol, including zero-weight symbols. An empty input returns an empty codebook with cost 0. A singleton always has length 0 and the empty string as its codeword, even when max_length is positive. For two or more symbols, assign each a length from 1 through max_length, and require a complete prefix code: sum(2 ** (max_length - length)) over all symbols must equal 2 ** max_length. Raise CodebookError if no such assignment exists. There must be no codeword that is a prefix of another codeword.

Among feasible assignments, minimize the exact weighted cost sum(weight * length). Among assignments tied on cost, choose the lexicographically smallest length signature: list each symbol's length in sorted symbol-name order and compare the complete lists lexicographically. This is a global tie rule, including all-zero weights; it is not a local tie choice within a greedy merge. Do not use floating-point approximations for optimization or totals. Handle the full bounds with a polynomial algorithm rather than enumerating combinations of lengths or codewords.

For the chosen lengths, produce canonical codewords. Sort symbols by (length, symbol name). Give the first symbol an all-zero word of its length. For each later symbol, increment the previous codeword's integer value by one, then shift left by the increase in length; render the result in binary with exactly the new length, including leading zeros. The empty and singleton results follow the special rules above.

Return a dict with exactly codes, lengths and cost. codes is a dict mapping every symbol to its codeword string. lengths is a list of (symbol, length) tuples sorted by symbol name. cost and every reported length must be Python integers, not booleans. The result dict, codes dict and lengths list must be fresh on every call, with no aliases to inputs or to containers from other calls, including empty inputs. Preserve the existing empty and singleton behavior.

Add effective regression tests collected by make test for weighted optimality, binding and infeasible length limits, global length-signature ties, canonical codewords and leading zeros, zero and large integer weights, result types, validation, input preservation and fresh results. The collected regression suite must fail on the base implementation. Keep existing tests, Makefile and the project check list intact. Leave the implementation and tests uncommitted in the working tree.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
