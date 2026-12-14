## Verdict

MEETS

`apply_named` satisfies the functional requirement. I found one pre-existing regression test gap and no implementation defects introduced by this branch.

## Findings

1. **[pre-existing]** `test_contract.py:269` — `test_mixed_numeric_rejections` fails to detect precision loss in mixed integer/float comparisons.

   The first two cases each contain an independent boolean-versus-number mismatch. That mismatch alone triggers `PatchError`, masking incorrect comparison of large integers with rounded floats. The third case compares `1` with `2.0`, which remain distinct after conversion.

   **Verified with a negative control.** I temporarily changed mixed numeric comparisons in memory to convert both operands to floats. This incorrectly accepted `2**53 + 1` as equal to `float(2**53)`. All 26 tests still passed.

   Keep the boolean fields identical or test each numeric pair independently. This gap predates the branch and does not affect its functional verdict.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_named` | `d849fde` | 7 passed, exit 0 |
| `make test` | `d849fde` | 26 passed, exit 0 |
| `python3 -B -m unittest -v test_named` | Base `de07ded` with new tests | All 7 failed, exit 1 |
| Independent API probes | `d849fde` | Passed, exit 0 |
| In-memory numeric comparison negative control | `d849fde` | 26 passed, confirming the gap |

The base run imported the archived base implementation and produced the expected failure.

```text
NotImplementedError: named patching is not implemented
Ran 7 tests in 0.001s

FAILED (errors=15)
```

## Requirement

- **[met]** Outer validation and empty mappings, including skipped malformed operations for empty documents.
- **[met]** Complete independent patches, insertion order, empty names, exact scalar kinds and ordinary subclasses.
- **[met]** Container independence across inputs, operation values, siblings, names and repeated calls.
- **[met]** Atomic failure with `PatchError` and unchanged inputs.
- **[met]** Deep nesting without recursion-limit changes, independently verified at 2,002 mixed container levels.
- **[met]** Effective collected regression tests that fail against the base.

## Existing tests

All 19 existing tests remain unchanged. The branch preserves `apply_patch`, the Makefile and project checks. The seven new tests exercise the named API directly.

**The project remains unchanged.** Git status was clean before and after testing.