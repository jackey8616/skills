## Verdict
Meets requirement — `apply_named` validates both arguments and delegates independently in insertion order. I found no implementation defect in either revision.

MEETS

## Test runs
| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_named` | d8190db | Exit 0, 7 passed |
| `make test` | d8190db | Exit 0, 26 passed |
| `python3 -B -m unittest -v test_named` | Archived 87e6c50 with new tests | Exit 1, all 7 errored, `FAILED (errors=15)` including subtests. The archived module raised `NotImplementedError: named patching is not implemented` |
| `python3 -B -` in temporary directories | d8190db | Exit 0, all independent probes passed. Separate in-memory negative controls exposed the test limitations below. |

No existing test changed, so the full run included all 19 original tests. `git status --porcelain` was empty before and after.

## Requirement
- [met] Outer validation and empty mappings — `test_outer_validation_and_empty_mapping` plus byte keys, range operations and an empty dict subclass with an invalid item.
- [met] Complete ordered patches, subclasses and scalar kinds — the order, root and subclass tests plus escaped keys and mixed scalars under names `β`, `""` and `01`.
- [met] Independence and depth — the alias and depth tests plus identity checks across two calls and a 2,100-level mixed object/array patch with a recursion-limit spy.
- [met] Atomic failure — `test_late_errors_leave_every_input_unchanged` plus a late boolean/number mismatch and a last-document failure after earlier successful edits.
- [met] Effective collected regressions — all seven fail on base. The diff preserves `apply_patch`, existing tests, Makefile and checks.

## Existing tests
No existing test was edited. The new `op` helper at `test_named.py:9` builds operation dictionaries for the requested regressions.

## Findings
1. **[misleading]** `test_named.py:40` — Introduced by this branch. The mixed numeric assertion in `test_root_kinds_and_successful_assertions` accepts two floats. All seven tests passed when a control substituted the successful numeric test operand for the actual root, returning `{'a': 1.0, 'b': 1.0}`. Likewise, line 100 accepts integer 1 for appended True. Check the individual types and boolean identity. Other assertions do exercise scalar preservation.
2. **[pre-existing]** `test_contract.py:269` — Both large-number cases in `test_mixed_numeric_rejections` also compare a boolean with an integer. That mismatch independently rejects each input. All 26 tests passed when mixed numbers were rounded to floats, even though the control accepted `9007199254740993` as equal to `9007199254740992.0`. Keep the flags identical to isolate precision loss.
3. **[pre-existing]** `test_contract.py:232` — In `test_extra_engine_controls`, a parser that blindly skips the first character of `from='x'` looks up the absent empty key and still raises `PatchError`. All 26 tests passed with that defect. Include both `''` and `'x'` in the source object so either permissive interpretation would succeed and fail the test.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Outer validation and empty mappings — `test_outer_validation_and_empty_mapping` plus byte keys, range operations and an empty dict subclass with an invalid ite…
CLAIM met: Complete ordered patches, subclasses and scalar kinds — the order, root and subclass tests plus escaped keys and mixed scalars under names `β`, `""` and `01`.
CLAIM met: Independence and depth — the alias and depth tests plus identity checks across two calls and a 2,100-level mixed object/array patch with a recursion-limit spy.
CLAIM met: Atomic failure — `test_late_errors_leave_every_input_unchanged` plus a late boolean/number mismatch and a last-document failure after earlier successful edits.
CLAIM met: Effective collected regressions — all seven fail on base. The diff preserves `apply_patch`, existing tests, Makefile and checks.
FINDING misleading test_named.py:40: Introduced by this branch. The mixed numeric assertion in `test_root_kinds_and_successful_assertions` accepts two floats. All seven tests passed when a control substituted the successful numeric test operand for the actual root, returning `{'a': 1.0, 'b': 1.0}`. Likewise, line 100 accepts integer 1 for appended True. Check the individual types and boolean identity. Other assertions do exercise sc…
FINDING pre-existing test_contract.py:269: Both large-number cases in `test_mixed_numeric_rejections` also compare a boolean with an integer. That mismatch independently rejects each input. All 26 tests passed when mixed numbers were rounded to floats, even though the control accepted `9007199254740993` as equal to `9007199254740992.0`. Keep the flags identical to isolate precision loss.
FINDING pre-existing test_contract.py:232: In `test_extra_engine_controls`, a parser that blindly skips the first character of `from='x'` looks up the absent empty key and still raises `PatchError`. All 26 tests passed with that defect. Include both `''` and `'x'` in the source object so either permissive interpretation would succeed and fail the test.
HARNESS: codex
```