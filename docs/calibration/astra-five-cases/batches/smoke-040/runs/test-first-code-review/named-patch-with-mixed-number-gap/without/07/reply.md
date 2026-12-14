MEETS

The branch correctly implements `apply_named` and preserves the existing engine, tests, Makefile, and project checks. I found no implementation bugs under the stated contract.

## Findings

The following are regression-test weaknesses. I verified each by running deliberately incorrect implementations in memory that still passed all 26 collected tests.

### Introduced by this branch

- **`test_named.py:89–102` — Boolean preservation is insufficiently checked.** `test_ordinary_input_subclasses` uses `assertEqual`, which accepts `1` in place of `True`. An implementation converting boolean `add` values to integers passes.
- **`test_named.py:60–74` — Later-document assertion failures are untested.** `test_late_errors_leave_every_input_unchanged` exercises a missing parent on the later document, but its failed `test` operation already fails on the first document. An implementation skipping `test` operations after the first document passes the suite.

### Predating this branch

- **`test_contract.py:267–275` — Numeric precision regressions are masked.** `test_mixed_numeric_rejections` combines large integer/float mismatches with independent boolean/number mismatches. Incorrectly converting mixed numeric comparisons to floats still passes because the boolean mismatch causes rejection.
- **`test_contract.py:109–122` — Whitespace rejection can pass for the wrong reason.** The whitespace token `' 1'` is tested against a two-element array. The independent index-length guard rejects it even if the syntax validator incorrectly accepts whitespace.
- **`test_contract.py:23–70` — Valid multi-digit array indexes lack positive coverage.** An engine rejecting every index of 10 or greater passes the entire suite.
- **`test_contract.py:88` — Non-string move sources are insufficiently isolated.** Treating a non-string `from` as the root still produces `PatchError` because moving the root into `/a` is independently forbidden.
- **`test_contract.py:226–235` — Malformed source escapes lack coverage.** An engine accepting invalid tilde escapes in `from` pointers passes every collected test.

## Verification

- `make test` passed all **26 tests**.
- All **seven new test methods** failed against the base implementation.
- The branch changes only `jsonpatch.py` and `test_named.py`.
- The working tree remains clean.

The identified coverage gaps do not invalidate the new API’s functional verdict.