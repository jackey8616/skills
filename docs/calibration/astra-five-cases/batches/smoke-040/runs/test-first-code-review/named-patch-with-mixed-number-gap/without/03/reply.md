## Functional verdict

MEETS

`apply_named` satisfies the requested behavior. It validates both outer arguments, preserves name order, and delegates independently to `apply_patch`. I found no implementation bugs in the new API or the existing engine under the documented contract.

## Findings

The following are regression coverage gaps. I confirmed each by introducing an incorrect implementation in an isolated copy and observing that all 26 tests still passed.

| Origin | Affected test | Finding |
|---|---|---|
| **Introduced** | `test_named.py:28–40` — `test_root_kinds_and_successful_assertions` | Every root-level `test` operation succeeds. An implementation that silently skips all root-level assertions passes. Add a failing root assertion, preferably on a later document. |
| **Introduced** | `test_named.py:40` — `test_root_kinds_and_successful_assertions` | Python equality treats `1` and `1.0` as equal. Returning the assertion operand `1.0` for both documents passes despite changing the first document's scalar type. Assert both result types explicitly. |
| **Introduced** | `test_named.py:22–25,100` | Nested boolean checks rely primarily on Python equality. An implementation converting booleans in arrays directly under object members to integers passes these tests. Check scalar types for the affected elements. |
| **Pre-existing** | `test_contract.py:267–275` — `test_mixed_numeric_rejections` | Both large mixed-number cases also contain independent boolean/number mismatches. They therefore pass even when mixed numeric comparisons incorrectly round both operands to floats. Isolate the precision mismatch. |
| **Pre-existing** | `test_contract.py:232` — `test_extra_engine_controls` | The malformed `from` pointer `'x'` refers to an absent member even if incorrectly normalized to `/x`. The test still passes when the engine accepts missing leading slashes. Use a document containing `x`. |
| **Pre-existing** | `test_contract.py:23–70` — `test_successes` | No successful move exercises an array append destination `/-`. An engine that rejects every such move passes the suite. |
| **Pre-existing** | `test_contract.py:90–92,127` | Descendant-move rejection does not effectively cover array-valued sources. Restricting the ancestry check to dictionary-valued sources passes. Add an array-valued source whose destination remains independently valid after removal. |
| **Pre-existing** | `test_contract.py:182–192` — `test_deep_finite_values` | The deep equality assertion uses matching values only. An equality implementation that skips comparison of nested singleton arrays passes. Add a deep mismatch at the innermost leaf. |

These gaps do not invalidate the new API's functional verdict. The implementation behaves correctly, and the new tests provide effective regression coverage overall.

## Verification

- Reviewed all implementation code and collected tests against `CONTRACT.md`.
- Branch `269649f` passed all 26 collected tests.
- Against base `332328b`, all seven new test methods failed, while all 19 existing tests passed.
- Confirmed `apply_patch`, existing tests, Makefile and project checks are unchanged.
- The working tree remains clean.