## Verdict

Meets requirement — `apply_named` passed the functional probes and all seven new tests fail on the base.

MEETS

I found no concrete implementation defects. I found six regression-test weaknesses, three introduced by this branch and three pre-existing.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | ba463bd | Exit 0, 7 passed |
| `make test` | ba463bd | Exit 0, 27 passed |
| `python3 -B -m unittest -v test_named` | 460bab5 archive with new tests | Exit 1, 0 of 7 passed, `FAILED (errors=15)`. The extracted module raised `NotImplementedError: named patching is not implemented` |
| `python3 -B -` with temporary probes | ba463bd | Exit 0, all checks below passed |
| `python3 -B -` with in-memory negative controls | ba463bd | Each regression described below still passed all 27 tests |

No existing test changed. The full suite ran all 20 base tests. Git status was clean before and after.

## Requirement

- [met] Outer validation and empty mappings passed `test_outer_validation_and_empty_mapping` and probes with a boolean name, bytes, and malformed operations on an empty mapping.
- [met] Complete ordered execution and scalar kinds passed the order and root tests plus probes with Unicode and empty names, mixed numeric types, and sequential add and copy operations.
- [met] Independence passed the occurrence and depth tests plus identity checks across shared roots, sibling lists, operation values, names and repeated calls with and without operations.
- [met] Atomic failure passed the late-error test and probes that failed after a copy or on the second document, preserving both inputs.
- [met] Subclasses and depth passed the subclass and depth tests plus a 2,000-level alternating object and array equality check with recursion-limit monitoring.
- [met] All seven new tests were collected and failed on the base. The diff leaves `apply_patch`, existing tests, Makefile and project checks intact.

## Existing tests

No existing tests were edited. The new `op` helper at `test_named.py:9` builds operations, the classes at lines 90–95 exercise subclasses, and the spy at line 111 checks recursion-limit calls.

## Findings

1. **[misleading]** `test_named.py:40` — **Introduced by this branch.** The mixed numeric assertion in `test_root_kinds_and_successful_assertions` accepts two floats because Python equates `1` and `1.0`. Returning the expected test value for each successful root assertion passed the suite. Check both result types explicitly.

2. **[misleading]** `test_named.py:45` — **Introduced by this branch.** The replacement has the same contents as both documents in `test_independent_occurrences_operations_and_calls`. Skipping root replacements on dict documents passed. A distinct replacement marker would prove the mutated list came from the operation.

3. **[misleading]** `test_named.py:100` — **Introduced by this branch.** The subclass test accepts integer `1` in place of appended `True`. Converting boolean add values to integers passed. Check each appended value by identity.

4. **[pre-existing]** `test_contract.py:278` — `test_pointer_escape_overlap` gives identical values to keys `~1` and `/` in both cases. Reversing the escape replacements passed even though `/~01` then selects `/`. Use different values for the two keys.

5. **[pre-existing]** `test_contract.py:270` — Both nested precision cases in `test_mixed_numeric_rejections` also contain a boolean versus number mismatch. Rounding nested mixed numbers to floats passed the suite while incorrectly accepting `[9007199254740993]` against `[9007199254740992.0]`. Keep the other fields identical.

6. **[pre-existing]** `test_contract.py:218` — `test_numeric_equality` uses Python equality to check the returned value. Replacing the root with the successful test operand passed even when it changed an integer to a float. Assert the original type as well.

All six findings were demonstrated using temporary in-memory implementation mutations. The actual implementation passed the independent probes. The project remains unchanged.