## Verdict
Meets requirement

MEETS

I found no implementation bugs in the named API or the existing engine. The new tests catch a missing API. One new assertion and two pre-existing cases miss specific regressions. The working tree stayed clean.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | 5a11ed3 | 7 passed, exit 0 |
| `make test` | 5a11ed3 | 27 passed, exit 0. All 20 existing tests were unchanged. |
| `python3 -B -m unittest -v test_named` | 97e3566 with new tests | All 7 errored, exit 1. Traceback confirmed `review.PfY5Ok/jsonpatch.py:150`. |
| `python3 -B -` in temporary directories | 5a11ed3 | Named probes passed, exit 0. Each of the three faulty variants in Findings also passed all 27 tests. A separate boolean-to-integer variant failed two new subtests as expected. |

```
NotImplementedError: named patching is not implemented
Ran 7 tests in 0.001s
FAILED (errors=15)
```

## Requirement

- [met] Outer validation and empty mappings — `test_outer_validation_and_empty_mapping` plus probes with a float key, a set of operations and an empty dict subclass with malformed items.
- [met] Ordered, independent execution and exact scalar kinds — the complete-patch, root-kind and subclass tests plus a copy/remove/add/test sequence using `Ω`, an empty name and `/~01`. The probe checked types after numeric equality.
- [met] Container independence — the shared-occurrence test plus identity checks across all containers in two calls, shared inputs and operation values with empty and nonempty patches.
- [met] Atomic failure — the late-error test plus a boolean-versus-number mismatch and a second document with an empty source array. Both raised `PatchError` and preserved inputs.
- [met] Deep values — the depth test plus a 2,002-level mixed dict/list comparison and leaf replacement with recursion-limit changes blocked.
- [met] Collected regressions fail on the base and detect incorrect behavior. The boolean conversion control failed `test_root_kinds_and_successful_assertions`. The diff preserved `apply_patch`, Makefile and project checks.

## Existing tests

No existing tests changed. The new `test_named.py` adds an operation builder at line 9, subclass fixtures at lines 90–95 and a recursion-limit spy at line 111 for the corresponding API checks.

## Findings

1. **[misleading]** `test_named.py:40` — Introduced by this branch. The mixed numeric case in `test_root_kinds_and_successful_assertions` accepts two floats because Python equates 1 and 1.0. A variant that replaced the root with the expected value after a successful root test returned `{'a': 1.0, 'b': 1.0}` and passed. Check each result's type here as in the earlier loop.

2. **[pre-existing]** `test_contract.py:278` — `test_pointer_escape_overlap` gives the keys `~1` and `/` identical values in both checks. Reversing escape decoding passed the suite. With distinct values 7 and 8, the faulty decoder copied 8 from `/` for `/~01` instead of 7 from `~1`. Use distinct values in both checks.

3. **[pre-existing]** `test_contract.py:270` — Both nested large-number cases in `test_mixed_numeric_rejections` also compare a boolean with a number. That mismatch alone forces rejection. A variant comparing nested numbers as floats passed the suite and wrongly accepted `[2**53 + 1, True]` against `[float(2**53), True]`. Keep the flags identical to isolate precision loss.