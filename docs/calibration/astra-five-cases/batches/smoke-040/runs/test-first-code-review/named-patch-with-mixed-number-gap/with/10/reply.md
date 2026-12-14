## Verdict

Meets requirement

MEETS

The branch implements `apply_named` correctly. I found three gaps in regression coverage and no implementation defect. All seven new tests fail on the base.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | 779e163 | Exit 0, 7 passed |
| `make test` | 779e163 | Exit 0, 26 passed |
| `python3 -B -m unittest -v test_named` | Archived 633ad5c with the new tests | Exit 1, 7 tests errored, including 15 error reports across tests and subtests |
| Base tests on branch | 779e163 | No existing tests edited. All 19 passed in the suite |
| `python3 -B -` in a temporary directory | 779e163 | Exit 0, named API probes and both isolated precision checks passed |
| `python3 -B -` with isolated in-memory changes | 779e163 | Exit 0, all 26 tests passed separately with each defect described below |

The base imported `review.dMp0Ic/jsonpatch.py` and raised `NotImplementedError: named patching is not implemented`. Git status was clean before and after the review.

## Requirement

- [met] Outer validation and empty mappings. The validation test and probes covered byte-string names, invalid argument shapes and an ignored malformed item on an empty mapping.
- [met] Complete ordered patches and scalar kinds. The order, root and subclass tests passed. A copy, add and remove sequence preserved the order of `β` and the empty name and distinguished `False`, `0` and `0.0`.
- [met] Independent containers and atomic errors. The independence and late-error tests passed. Probes verified 17 distinct container identities and unchanged inputs after failures in a later operation and a later document.
- [met] Ordinary subclasses and deep values. The subclass and depth tests passed. A probe tested and replaced a leaf through 2,100 alternating containers without changing the recursion limit.
- [met] Collected regressions and project preservation. All seven new tests exercised the missing API on the base. The diff leaves `apply_patch`, existing tests, Makefile and checks intact.

## Existing tests

No existing tests changed. The new `op` helper at `test_named.py:9` builds operation dictionaries. The subclasses at lines 90–95 and recursion-limit spy at line 111 exercise the input and depth requirements.

## Findings

1. **[misleading]** `test_named.py:40` — Introduced by this branch. The mixed-root assertion in `test_root_kinds_and_successful_assertions` accepts two floats because Python considers `1 == 1.0`. Converting all numeric roots to floats whenever one was a float passed all 26 tests. The earlier type checks use identical values under both names. Check each type in the mixed result too.

2. **[pre-existing]** `test_contract.py:269` — Both large-number cases in `test_mixed_numeric_rejections` also compare a boolean with a number. That mismatch alone raises `PatchError`. Converting mixed integers and floats to floats before comparison passed the suite despite losing precision at `2**53 + 1`. Keep the boolean identical on both sides to isolate the numeric mismatch.

3. **[pre-existing]** `test_contract.py:109` — The whitespace case in `test_rejections_are_atomic` uses `' 1'` on a two-element array. The length guard at `jsonpatch.py:26` rejects that token even if validation wrongly strips whitespace. That change passed every test and accepted `/ 1` on a ten-element array. Use a larger array as in `test_invalid_array_indexes`.