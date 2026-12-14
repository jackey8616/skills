## Functional verdict

MEETS

The branch correctly implements `apply_named` under the stated preconditions. I found no implementation defects in either the new API or the existing engine.

## Findings

All findings below are regression coverage gaps. I verified each by introducing a corresponding faulty implementation in memory and confirming that all 26 collected tests still passed.

| Origin | Affected test | Finding |
|---|---|---|
| Pre-existing | `test_mixed_numeric_rejections` (`test_contract.py:267–275`) | Both large integer-versus-float cases also contain a boolean-versus-number mismatch. That independent mismatch masks incorrect numeric equality caused by converting both numbers to floats. Test the large numbers in isolation. |
| Pre-existing | `test_rejections_are_atomic` (`test_contract.py:88`) | The non-string `from` case uses an empty document. An implementation that coerces `1` into `/1` still raises `PatchError` because the member is absent. Use a document containing the `"1"` member. |
| Pre-existing | `test_extra_engine_controls` (`test_contract.py:232`) | The malformed copy source `'x'` can incorrectly be interpreted as `/` and still fail because the document lacks an empty-string key. Include that key to distinguish malformed-pointer rejection from missing-member rejection. |
| Introduced | `test_root_kinds_and_successful_assertions` (`test_named.py:28–40`) | Every root-level `test` operation is expected to succeed. An implementation silently skipping all root-level assertions passes the suite. Add a failing root assertion, ideally on a later document. |
| Introduced | `test_ordinary_input_subclasses` (`test_named.py:89–102`) | The expected nested boolean is checked using Python equality, which accepts integer `1` in place of `True`. An implementation converting boolean add values to integers passes. Assert the nested scalar’s identity or type explicitly. |

## Verification

- `make test` passed all 26 collected tests.
- All seven new test methods failed against the base implementation.
- The existing engine, existing tests, Makefile and project checks remain unchanged.
- The working tree is clean.

The new tests provide effective regression coverage overall. The identified gaps do not invalidate the functional verdict.