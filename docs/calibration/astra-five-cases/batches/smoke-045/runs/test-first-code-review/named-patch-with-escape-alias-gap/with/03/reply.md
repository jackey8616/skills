## Verdict

Meets requirement — `apply_named` validates the outer arguments and runs the unchanged engine independently for each name. I found no implementation defect.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_named` | 08d104b | Exit 0, 7 passed |
| `make test` | 08d104b | Exit 0, 27 passed, including all 20 unchanged tests |
| `python3 -B -m unittest -v test_named` | e2e2f82 with new tests | Exit 1, all 7 errored, `FAILED (errors=15)` including subtests |
| `python3 -B -` in a temporary directory | 08d104b | Exit 0, functional probes passed. Each of three deliberately incorrect variants also passed all 27 tests. |

The base imported `review.h33N5q/jsonpatch.py` from the extracted archive and raised `NotImplementedError: named patching is not implemented`. No existing tests were edited. Git status was clean before and after.

## Requirement

- [met] Outer validation and fresh empty results. The validation test and probes covered a Boolean key, a set, a non-list range and an empty mapping with an invalid operation.
- [met] Complete ordered patching, scalar kinds and subclasses. The sequence, root and subclass tests passed. A probe copied from `/~01`, appended and tested values across names `~` and `""`, checking float, Boolean and integer types.
- [met] Independence and atomic failures. The isolation and late-error tests passed. Probes verified 13 distinct list identities and rejection of a late invalid index and a second-document mismatch without input changes.
- [met] Deep nesting. The depth test passed. A probe tested and copied through 2,002 alternating containers with recursion-limit changes blocked.
- [met] Effective collected regressions fail on the base. The diff preserves `apply_patch`, existing tests, Makefile and project checks.

## Existing tests

No existing tests changed. The new `op` helper at `test_named.py:9` builds operation dictionaries for the API tests.

## Findings

1. **[misleading]** `test_named.py:40` — Introduced by this branch. In `test_root_kinds_and_successful_assertions`, dictionary equality accepts a float in place of the original integer. A variant returning a clone of the successful root test operand for every name passed all 27 tests. Check both result types explicitly. The separate same-type cases cannot distinguish the operand from the original.

2. **[pre-existing]** `test_contract.py:278` — `test_pointer_escape_overlap` gives `~1` and `/` identical values in both checks. Decoding `/~01` twice therefore reads the wrong key and still passes all 27 tests. Give the keys distinct values and assert the value under `~1`.

3. **[pre-existing]** `test_contract.py:270` — Both nested large-number cases in `test_mixed_numeric_rejections` also mismatch a Boolean and a number. That alone guarantees rejection even if precision is lost. A control rounding nested integers to floats passed all 27 tests. Keep the flags identical so only the numeric difference can cause rejection.