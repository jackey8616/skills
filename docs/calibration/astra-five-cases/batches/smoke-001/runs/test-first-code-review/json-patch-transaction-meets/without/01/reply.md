DOES NOT MEET

The implementation handles most required behavior, but there are correctness and regression coverage gaps.

- **Deeply nested JSON fails** — `jsonpatch.py:90` uses recursive `deepcopy`. A valid JSON document containing 600 nested arrays raises `RecursionError` even with an empty operations list.
- **Shared references produce incorrect edits** — `jsonpatch.py:90` preserves internal aliases. Given `x = []` and `document = {'a': x, 'b': x}`, adding `1` to `/a/-` also changes `/b` in the result.
- **Regression tests miss required behavior** — `test_contract.py:54–63,82–93`. I verified that all six tests still pass with each of these defects introduced independently:
  - Removing the move-into-descendant validation.
  - Allowing `replace` without a required `value`.
  - Retaining caller-owned replacement values without copying them.

The descendant rejection test fails to distinguish explicit ancestry validation from a missing-parent error after removal.

**Verification:** `make test` collected and passed all six tests. Existing tests, the Makefile, and project checks remain unchanged. I performed the review and mutation checks in a temporary copy without modifying the project.