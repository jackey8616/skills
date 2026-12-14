## Verdict

MEETS

I found no implementation defect in `apply_named` or the existing engine. All seven new tests fail on the base and pass on the branch.

The audit identified **four regression-test weaknesses**, one introduced by this branch and three pre-existing. I confirmed each using a deliberately faulty implementation that still passed all 27 collected tests.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_named` | Branch `3d1d6ef` | Exit 0, 7 passed |
| `make test` | Branch `3d1d6ef` | Exit 0, 27 passed |
| `python3 -B -m unittest -v test_named` | Base `c372f30` with new tests | Exit 1, all 7 methods errored |
| `python3 -B -` in temporary directories | Branch | Exit 0, independent functional probes passed |
| Mutation controls in temporary directories | Branch | All four faulty variants independently passed all 27 tests |

The base run confirmed that it imported the archived implementation and reached its stub.

```text
NotImplementedError: named patching is not implemented
Ran 7 tests in 0.001s

FAILED (errors=15)
```

## Requirement

- **[met] Outer validation and empty mappings.** Tests and independent probes confirmed rejection of invalid shapes and non-string names, acceptance of empty names, and skipping malformed operations for empty mappings.
- **[met] Ordered independent patches and scalar preservation.** Tests and probes covered subclasses, escaped pointers, complete operation sequences, mixed numeric roots, and distinct boolean, integer and floating-point values.
- **[met] Container independence and nesting.** Identity checks confirmed separation across inputs, operation values, names, sibling occurrences and calls. A 2,002-level mixed array/object probe passed without changing the recursion limit.
- **[met] Atomic errors.** Later-operation and later-document failures raised `PatchError` and preserved the inputs.
- **[met] Regression tests and project integrity.** All seven new tests are collected and fail on the base. The branch preserves `apply_patch`, existing tests, Makefile and project checks.

## Existing tests

No existing tests were edited, moved or removed. All 20 existing tests ran against the branch implementation.

The new `op` helper at `test_named.py:9`, input subclasses at line 90 and recursion-limit mock at line 111 support the stated requirements.

## Findings

### 1. Mixed numeric root preservation is insufficiently asserted

**[misleading] Introduced by this branch — `test_named.py:40`, `test_root_kinds_and_successful_assertions`**

The mixed numeric case uses dictionary equality to check that integer `1` and floating-point `1.0` retain their respective types. Python considers those values equal.

I substituted an implementation that returned the successful root `test` operation's expected numeric value for every name. It converted both results to floats, and all 27 tests passed.

Assert each result's type separately, as the earlier cases in this same test already do.

### 2. Pointer escape overlap test cannot detect incorrect decoding order

**[pre-existing] `test_contract.py:278–285`, `test_pointer_escape_overlap`**

Both candidate keys, `~1` and `/`, contain identical values in both assertions. Consequently, selecting the wrong key produces the expected result.

I reversed the decoder's replacement order. The pointer `/~01` incorrectly resolved to `/` instead of `~1`, yet all 27 tests passed.

Give the two keys distinguishable values and assert the value stored under `~1`.

### 3. Nested numeric precision checks are masked by unrelated mismatches

**[pre-existing] `test_contract.py:270–271`, `test_mixed_numeric_rejections`**

Both nested precision cases also contain a boolean-versus-number mismatch. That mismatch independently requires rejection, masking incorrect numeric comparison.

I introduced precision loss in nested mixed numeric comparisons. The faulty implementation considered `[2**53 + 1]` equal to `[float(2**53)]`, and all 27 tests passed.

Keep the boolean fields identical so that numerical precision is the sole reason for rejection.

### 4. Numeric equality tests permit unintended value replacement

**[pre-existing] `test_contract.py:220`, `test_numeric_equality`, and `test_contract.py:49`**

The successful numeric comparisons use ordinary Python equality. They cannot detect a successful `test` operation overwriting an integer target with an equal floating-point expected value.

I introduced that mutation into `apply_patch`. All 27 tests passed.

Verify the original numeric type after successful comparisons, including nested targets.

---

**Workspace integrity:** Git status was clean before and after the review. All throwaway probes and mutation controls ran outside the project. No project files were changed.