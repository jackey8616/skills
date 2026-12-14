## Findings

| Origin | Affected test | Issue |
|---|---|---|
| Pre-existing | `test_contract.py:278–285`, `test_pointer_escape_overlap` | Both `~1` and `/` contain identical values. Reversing the required escape-decoding order incorrectly resolves `/~01` to `/`, yet every test passes. Use distinguishable values. |
| Pre-existing | `test_contract.py:266–276`, `test_mixed_numeric_rejections` | Both nested precision cases also contain a Boolean-versus-number mismatch. That independently causes rejection, masking incorrect numeric comparison. Converting nested numbers to floats still passes the suite. |
| Pre-existing and repeated by branch | `test_contract.py:217–220`, `test_named.py:40` | Ordinary Python equality cannot distinguish `1` from `1.0`. An implementation that replaces the target with the successful `test` operand passes the entire suite, despite changing the original scalar type. |
| Branch-introduced | `test_named.py:14–26`, `test_complete_patch_for_each_name_in_order` | The final `test` succeeds for every document. Skipping it for every name after the first still passes all tests. A case where only a later document fails that assertion would detect this. |
| Branch-introduced | `test_named.py:42–55` and `104–120` | The container replacement values reproduce the original documents. Silently skipping root replacement for container documents still passes the suite. Use distinct replacement content while retaining the independence checks. |
| Branch-introduced coverage gap | `test_named.py:89–102`, `test_ordinary_input_subclasses` | The assertion accepts integer `1` in place of Boolean `True`. Converting Boolean `add` values to integers passes every collected test. An identity assertion would detect this. |

I verified these gaps using in-memory implementation mutations. None required modifying project files.

**No implementation bugs were found** in either the existing engine or the new `apply_named` implementation.

## Functional verdict

MEETS

`apply_named` validates both outer arguments, preserves name order, delegates independently to `apply_patch`, and correctly handles empty mappings, errors, shared inputs, subclasses and deep nesting. The existing engine, tests, Makefile and project checks remain intact.

## Verification

- All 27 collected tests passed on the branch.
- All seven new tests failed against the base implementation.
- The working tree remained clean.

The regression-test gaps above warrant improvement, but they do not invalidate the new API’s functional compliance.