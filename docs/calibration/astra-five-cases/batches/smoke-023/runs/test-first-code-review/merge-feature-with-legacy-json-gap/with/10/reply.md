## Verdict

Meets requirement — The branch implements the specified merge policy. I found no implementation bug in either module. All findings concern unchanged JSON tests.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_merge_contract` | e624be5 | Exit 0, 7 passed |
| `make test` | e624be5 | Exit 0, 22 passed, including all 15 unchanged tests |
| Same focused command in a verified base extract | 595c87c with new tests | Exit 1, all 7 methods failed, `FAILED (failures=2227, errors=2)` counting subtests |
| `python3 -B -` with seed 85, targeted merges and invalid arguments | e624be5 | Exit 0, 2,008 merges and 9 rejections passed |
| `python3 -B -` with deep objects, nested moves and in-memory negative controls | e624be5 | Exit 0, direct probes passed. All 12 JSON tests passed for each faulty variant reported below. |

The base returned whole-document conflicts for independent edits and lacked validation. One failure was `AssertionError: Lists differ: [('conflict', ['a', 'b'], ['x', 'b'], ['a', 'y'])] != [('ok', ['x', 'y'])]`. No existing tests changed. `git status --porcelain` was empty before and after.

## Requirement

- [met] Validation, opaque lines, input preservation and the 160-line bound passed the validation, opaque-line and full-bound tests plus probes with bytes, embedded newlines and 160 repeated lines. The implementation uses only Python built-ins.
- [met] Canonical LCS ties, gap edits, boundaries, same-position insertions and transitive components passed the exhaustive and targeted tests plus 2,000 randomized oracle comparisons and a three-edit overlap chain.
- [met] Projection, conflict boundaries, empty results, coalescing, unchanged and unilateral behavior passed the chunk tests and probes including independent deletions of opposite lines. Payload identities were checked across all 2,008 merges.
- [met] All seven new methods ran under Make and failed on the base. The Makefile, existing tests and project checks are unchanged.

## Existing tests

No existing test was edited, renamed or removed. The new helpers `all_alignment_oracle` and `oracle` in `test_merge_contract.py:8` and `:19` independently check alignment ties and region construction.

## Findings

1. **[pre-existing]** `test_json_contract.py:169` — `test_object_member_order` accidentally presents identical key orders to the comparator. The stack in `jsonpatch.py:80` reverses the document from `b,a` to `a,b`, matching the expected object. Comparing ordered key lists passed every JSON test. Use both input orders against one fixed expectation.

2. **[pre-existing]** `test_json_contract.py:67` — `test_successes` uses Python equality, so returning integers for boolean roots passed. The same comparison can hide boolean-to-number input mutations. Check JSON types as well as values.

3. **[pre-existing]** `test_json_contract.py:94` — `test_rejections_are_atomic` missed two faulty equality rules. Accepting a subset of expected object keys let `{}` match `{"x":1}`. Allowing a numeric tolerance of 0.5 let `1` match `1.25`. Both variants passed separately.

4. **[pre-existing]** `test_json_contract.py:73` — The missing-op case `{}` also lacks a path and value. Defaulting a missing op to add passed. Accepting tuples as operations also passed. An otherwise valid add without `op` and an empty tuple isolate these checks.

5. **[pre-existing]** `test_json_contract.py:35` — The move cases missed premature destination-parent validation. Moving `/0` to `/1/x` in `[5,0,{}]` must yield `[0,{"x":5}]`. Checking the parent before removal rejected this valid move while passing the suite.

6. **[pre-existing]** `test_json_contract.py:42` — The copy cases passed when copy alone used raw source tokens. That variant rejected copying `/a~1b` from `{"a/b":2}`. The escaped source at line 48 exercises move.

7. **[pre-existing]** `test_json_contract.py:147` — Shared occurrences and 2,000-level nesting are tested only with lists. Recursive `deepcopy` for dictionaries passed despite its depth limit. Preserving shared dictionaries in a list also passed even though editing one occurrence changed both.

8. **[pre-existing]** `test_json_contract.py:179` — `test_recursion_limit_preserved` checks only the final limit. Temporarily raising it to 4,000 during cloning and restoring it passed. Monitoring calls to `sys.setrecursionlimit` during patching would catch this.