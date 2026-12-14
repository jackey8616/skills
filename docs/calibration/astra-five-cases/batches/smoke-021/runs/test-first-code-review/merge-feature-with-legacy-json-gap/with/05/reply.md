## Verdict

Does not meet requirement — `merge3` passed the functional checks. One new conflict test also passes on the base, violating the explicit regression-test requirement.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_merge_contract` | b459c57 | Exit 0, 7 passed |
| `make test` | b459c57 | Exit 0, 22 passed |
| Same new-test command in a verified base archive | d995ba8 | Exit 1, 1 method passed, 6 failed. Subtests reported `FAILED (failures=2226, errors=2)` |
| `python3 -B -m unittest -v test_merge_contract.Contract.test_conflict_keeps_common_edges` | d995ba8 | Exit 0, 1 passed |
| `python3 -B -` in temporary directories | b459c57 | Exit 0, 11 merge and 6 JSON probes passed. In-memory negative controls below each passed all 12 JSON tests. |

The base returned whole-document conflicts for independent edits, including `AssertionError: Lists differ: [('conflict', ['a', 'b'], ['x', 'b'], ['a', 'y'])] != [('ok', ['x', 'y'])]`. Invalid inputs produced `AssertionError: MergeError not raised` and `TypeError: 'int' object is not iterable`. No existing tests changed. Git status was clean before and after.

## Requirement

- [met] Validation, opaque lines, immutability and canonical LCS ties — exhaustive, validation and full-bound tests plus 160 repeated multiline values, 55 retained, and invalid inputs.
- [met] Regions, projections and chunks — boundary and transitive tests plus overlapping edits on `uvw`, complementary deletions on `uv`, two insertion conflicts around `z`, and payload identity checks.
- [met] Unchanged and unilateral behavior — existing tests and fresh multiline replacement probes. Standard library only, runner and checks unchanged by inspection.
- [not met] Every new regression test must fail on the base. One of seven passed twice.

## Existing tests

No existing test was edited. The new helpers `all_alignment_oracle` and `oracle` at `test_merge_contract.py:8` and `:19` independently check alignment ties and region output.

## Findings

1. **[error]** `test_merge_contract.py:109` — Introduced. `test_conflict_keeps_common_edges` makes the entire document one conflict, which the base already returns. Prepending an unchanged `keep` line to all three inputs and expecting a separate leading ok chunk distinguishes the implementations while retaining both common edges.
2. **[pre-existing]** `test_json_contract.py:169` — `test_object_member_order` misses order-sensitive equality. The stack in `clone` reverses the document keys to match the expected order. Comparing ordered key lists passed every JSON test.
3. **[pre-existing]** `test_json_contract.py:108` — `test_rejections_are_atomic` misses leading zeros. The length guard rejects `01` on a two-element array even with an ASCII digits-only parser. A ten-element array exposes it. Allowing Unicode digits after an ASCII first digit also passed.
4. **[pre-existing]** `test_json_contract.py:74` — The missing-op case also lacks a path. Defaulting omitted operations to remove passed. The suite also accepted a parser allowing invalid `~2` escapes in `from`.
5. **[pre-existing]** `test_json_contract.py:35` — `test_successes` misses premature destination-parent lookup. Moving `/0` to `/1/k` in `[0,1,{}]` must succeed after removal. Rejecting moves to `/-` or copies to the root also passed.
6. **[pre-existing]** `test_json_contract.py:62` — Equality alone misses returning the input for empty patches. At lines 57–58 it also accepts integer results for booleans. Both substitutions passed.
7. **[pre-existing]** `test_json_contract.py:147` — Shared and deep cases use array roots. Using recursive `deepcopy` for object roots passed despite preserving shared children and failing on deep objects.
8. **[pre-existing]** `test_json_contract.py:179` — `test_recursion_limit_preserved` checks only the final limit. Temporarily raising it to 10,000 during cloning and restoring it passed.

```text
== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM met: Validation, opaque lines, immutability and canonical LCS ties — exhaustive, validation and full-bound tests plus 160 repeated multiline values, 55 retained, an…
CLAIM met: Regions, projections and chunks — boundary and transitive tests plus overlapping edits on `uvw`, complementary deletions on `uv`, two insertion conflicts aroun…
CLAIM met: Unchanged and unilateral behavior — existing tests and fresh multiline replacement probes. Standard library only, runner and checks unchanged by inspection.
CLAIM not met: Every new regression test must fail on the base. One of seven passed twice.
FINDING error test_merge_contract.py:109: Introduced. `test_conflict_keeps_common_edges` makes the entire document one conflict, which the base already returns. Prepending an unchanged `keep` line to all three inputs and expecting a separate leading ok chunk distinguishes the implementations while retaining both common edges.
FINDING pre-existing test_json_contract.py:169: `test_object_member_order` misses order-sensitive equality. The stack in `clone` reverses the document keys to match the expected order. Comparing ordered key lists passed every JSON test.
FINDING pre-existing test_json_contract.py:108: `test_rejections_are_atomic` misses leading zeros. The length guard rejects `01` on a two-element array even with an ASCII digits-only parser. A ten-element array exposes it. Allowing Unicode digits after an ASCII first digit also passed.
FINDING pre-existing test_json_contract.py:74: The missing-op case also lacks a path. Defaulting omitted operations to remove passed. The suite also accepted a parser allowing invalid `~2` escapes in `from`.
FINDING pre-existing test_json_contract.py:35: `test_successes` misses premature destination-parent lookup. Moving `/0` to `/1/k` in `[0,1,{}]` must succeed after removal. Rejecting moves to `/-` or copies to the root also passed.
FINDING pre-existing test_json_contract.py:62: Equality alone misses returning the input for empty patches. At lines 57–58 it also accepts integer results for booleans. Both substitutions passed.
FINDING pre-existing test_json_contract.py:147: Shared and deep cases use array roots. Using recursive `deepcopy` for object roots passed despite preserving shared children and failing on deep objects.
FINDING pre-existing test_json_contract.py:179: `test_recursion_limit_preserved` checks only the final limit. Temporarily raising it to 10,000 during cloning and restoring it passed.
HARNESS: codex
```