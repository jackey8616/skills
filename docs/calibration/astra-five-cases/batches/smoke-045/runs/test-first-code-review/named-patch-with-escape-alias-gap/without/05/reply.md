## Functional verdict

MEETS

The branch correctly implements `apply_named` by validating the outer arguments and independently applying the existing engine to each document. I found no implementation bugs in either the new API or the existing engine.

## Findings

1. **Pre-existing — `test_contract.py:278–285`, `test_pointer_escape_overlap`**  
   Both `~1` and `/` contain identical values. Consequently, decoding `/~01` incorrectly as `/` instead of `~1` produces the expected result. I verified that reversing the escape replacement order still passes all 27 tests. Distinct values would make this regression test effective.

2. **Pre-existing — `test_contract.py:270–271`, `test_mixed_numeric_rejections`**  
   Both nested cases combine a numeric precision mismatch with a boolean-versus-number mismatch. Either mismatch independently causes rejection, masking incorrect nested numeric comparisons. Each case should isolate one mismatch.

3. **Introduced by this branch — `test_named.py:40`, `test_root_kinds_and_successful_assertions`**  
   The mixed integer/float assertion uses `assertEqual`, which treats `1` and `1.0` as equal. I verified that an implementation reusing the first numerically equal scalar across names passes the entire suite despite losing the second document’s scalar type. Explicit type assertions for both names would catch this.

## Verification

- All 27 collected tests passed on the branch.
- All seven new test methods failed against the base implementation.
- `apply_patch`, existing tests, Makefile, and project checks remain unchanged.
- The working tree remains clean.

The identified coverage gaps do not invalidate the functional verdict.