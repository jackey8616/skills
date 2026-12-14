## Findings

I found five regression-test weaknesses. I found no implementation bugs in either `apply_named` or the existing engine.

| Origin | Affected test | Finding |
|---|---|---|
| Pre-existing | `test_contract.py:267–275` — `test_mixed_numeric_rejections` | Both large mixed-number comparisons are masked by independent boolean-versus-number mismatches. An incorrect implementation that converts mixed numeric operands to floats passes the entire suite. |
| Pre-existing | `test_contract.py:119–122` — `test_invalid_array_indexes` | The non-ASCII digit cases cover only the first digit. An incorrect index pattern accepting Unicode digits after an ASCII leading digit passes every test. |
| Introduced | `test_named.py:40` — `test_root_kinds_and_successful_assertions` | Python equality masks the distinction between `1` and `1.0`. Returning the assertion's expected float for both documents passes despite changing the first document's scalar type. |
| Introduced | `test_named.py:42–55,104–120` — independence and deep-value tests | The root replacement values are structurally identical to the original documents. An implementation that silently skips root replacement for container documents passes the suite. |
| Introduced | `test_named.py:60–74` — `test_late_errors_leave_every_input_unchanged` | The later-document failure exercises only `add`. An implementation that skips every `test` operation after the first document passes all tests. A successful assertion on the first document followed by a failed assertion on another would expose this. |

I confirmed each weakness using in-memory implementation mutations that passed all 26 collected tests.

## Functional verdict

MEETS

`apply_named` correctly validates the outer arguments, preserves name order, delegates independently to `apply_patch`, and handles empty mappings as required. The new tests provide effective regression coverage despite the specific gaps above.

`make test` passed all 26 tests. All seven new test methods failed against the base implementation. The existing engine, tests, Makefile and project checks are unchanged.

The working tree remains clean.