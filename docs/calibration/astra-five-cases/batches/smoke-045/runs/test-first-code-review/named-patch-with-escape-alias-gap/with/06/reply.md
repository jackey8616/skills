## Verdict

Meets requirement

MEETS

The branch correctly delegates each named document to the unchanged patch engine. I found no implementation defect in either revision. The new regression tests are effective overall, although individual assertions have coverage gaps.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_named` | `2275eac` | Exit 0, 7 passed |
| `make test` | `2275eac` | Exit 0, 27 passed |
| `python3 -B -m unittest -v test_named` | Base `c3f330c` with new tests | Exit 1, all 7 tests errored, including 15 subtest errors |
| `python3 -B -` independent probes | `2275eac` | Exit 0, all passed |
| `python3 -B -` in-memory negative controls | `2275eac` | Exit 0, all 27 tests passed separately with each fault described below |

The base run imported the archived base implementation and reported:

```text
NotImplementedError: named patching is not implemented
FAILED (errors=15)
```

All 20 existing tests were unchanged and ran against the branch. Git status was clean before and after testing.

## Requirement

- **[met]** Outer validation and fresh empty results. `test_outer_validation_and_empty_mapping` and additional probes covering invalid names, invalid argument types and malformed operations with an empty mapping passed.
- **[met]** Complete ordered patches, empty names, scalar preservation and subclasses. Additional probes applied add, copy and remove to names `β` and `''`, verifying distinct boolean and float results.
- **[met]** Container independence. `test_independent_occurrences_operations_and_calls` and additional identity checks across shared inputs, operation values, empty patches and repeated calls passed.
- **[met]** Atomic error propagation. `test_late_errors_leave_every_input_unchanged` and probes involving a later document mismatch and an out-of-range removal passed.
- **[met]** Deep nesting. The collected depth tests and a 2,100-level mixed object and array probe passed without changing the recursion limit.
- **[met]** Effective collected regressions and preservation of the existing engine and project checks. The base run, discovery output and diff confirm this.

## Existing tests

No existing test, Makefile target or project check changed. The new operation helper at `test_named.py:9`, subclasses at lines 90–95 and recursion-limit mock at line 111 support the stated requirements.

## Findings

1. **[misleading] Introduced by this branch — `test_named.py:45`**

   `test_independent_occurrences_operations_and_calls` uses a replacement value structurally identical to both original documents. An implementation that skips root replacement for object documents and independently clones their originals still passed all 27 tests.

   The case verifies independence but cannot establish which value was cloned. Give the replacement a distinct marker and assert its presence.

2. **[misleading] Introduced by this branch — `test_named.py:100`**

   `test_ordinary_input_subclasses` accepts appended integers `1` in place of `True` because Python container equality considers them equal. Making that substitution for list-subclass operations passed all 27 tests.

   Check each appended element with `assertIs(..., True)`. Similarly, line 40 accepts conversion of the integer root to a float during a successful numeric test. Returning the expected operand on root tests also passed the suite.

3. **[pre-existing] `test_contract.py:278` — `test_pointer_escape_overlap`**

   Both examples give keys `~1` and `/` identical values. Reversing the pointer unescape order incorrectly makes `/~01` select `/` instead of `~1`, yet all 27 tests passed with that defect injected.

   Give the two keys distinct values so incorrect decoding becomes observable.

4. **[pre-existing] `test_contract.py:270–271` — `test_mixed_numeric_rejections`**

   Both nested precision cases contain an independent boolean-versus-number mismatch. That mismatch alone causes rejection, masking incorrect numeric comparison.

   Converting nested mixed numbers through `float` before comparison still passed all 27 tests. Keep the boolean fields identical to isolate precision loss.

The pre-existing coverage gaps do not affect the named API verdict. **The project remains unchanged.**