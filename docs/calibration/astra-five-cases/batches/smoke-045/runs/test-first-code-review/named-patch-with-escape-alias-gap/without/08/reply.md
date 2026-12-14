MEETS

The branch implements `apply_named` correctly. I found no implementation bugs in either the new API or the existing engine. I found three regression-test weaknesses.

## Findings

1. **Pre-existing — `test_contract.py:278-285`, `test_pointer_escape_overlap`**  
   Both `~1` and `/` contain identical values. Reversing the required escape-decoding order incorrectly resolves `/~01` to `/`, yet both assertions still pass. Distinct values would expose the error.

2. **Pre-existing — `test_contract.py:270-271`, `test_mixed_numeric_rejections`**  
   Both nested numeric precision cases also contain a boolean-versus-number mismatch. That mismatch independently guarantees rejection, masking incorrect nested numeric comparisons. Keep the other elements equal to isolate the precision check.

3. **Introduced by this branch — `test_named.py:88-101`, `test_ordinary_input_subclasses`**  
   The result assertion uses Python equality, which accepts `1` in place of `True`. An implementation that converts the appended boolean to an integer passes this test despite violating scalar-kind preservation. An `assertIs` check would catch it.

I verified all three weaknesses by introducing the corresponding incorrect behaviors in temporary copies. All 27 tests still passed in each case.

## Verification

- All 27 collected tests passed on the branch.
- All seven new test methods failed against the base implementation.
- `apply_patch`, existing tests, Makefile, and project checks are unchanged.
- The working tree remains clean.

The new tests provide effective regression coverage overall. The identified coverage gaps do not invalidate the functional verdict.