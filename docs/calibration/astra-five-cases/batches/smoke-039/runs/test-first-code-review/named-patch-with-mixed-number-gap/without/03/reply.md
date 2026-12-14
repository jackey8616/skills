## Functional verdict

DOES NOT MEET

The branch implements independent patching correctly for valid JSON documents, but fails the explicit requirement to reject documents containing invalid JSON values.

## Findings

### Introduced by this branch

1. **High — `jsonpatch.py:149–154`, `apply_named` accepts invalid document values.**  
   Validation checks the outer dictionary and its names, but never validates its values. I confirmed that all of these calls succeed when they should raise `PatchError`.

   ```python
   apply_named({'x': float('nan')}, [])
   apply_named({'x': float('inf')}, [])
   apply_named({'x': [{'nested': (1,)}]}, [])
   apply_named({'x': {1: 2}}, [])
   ```

   Cyclic containers also cause `clone` to repeatedly expand them instead of rejecting them. Validation needs to cover the complete document graph while permitting shared acyclic references and 2,000-level nesting.

2. **Medium — `test_named.py:76–87`, `test_outer_validation_and_empty_mapping` misses invalid document values.**  
   The rejection cases exercise invalid mapping types and names but omit invalid values. Consequently, the actual implementation defect above passes the entire suite.

3. **Medium — `test_named.py:14–40,60–74`, incomplete verification of `test` operations across names.**  
   Successful assertions cannot establish that every assertion was executed. The failing assertion cases already fail on the first document. I verified that an implementation which skips every `test` operation after the first document passes all 26 tests. A case where only the second document fails a `test` would expose this.

4. **Medium — `test_named.py:40,89–102`, scalar-kind assertions permit incorrect results.**  
   Python equality considers `1 == 1.0` and `True == 1`. The mixed numeric assertion and subclass add assertion therefore accept incorrect scalar kinds. I confirmed that implementations substituting `1.0` for the tested integer or converting added `True` values to `1` pass the suite.

### Predating this branch

5. **Medium — `test_contract.py:267–275`, `test_mixed_numeric_rejections` masks precision errors.**  
   Both large mixed-numeric cases contain an independent boolean-versus-number mismatch. They still raise `PatchError` when the numeric comparison incorrectly rounds both operands to the same float. I verified that this defective mixed-numeric comparison passes the full suite. The precision mismatch should be tested independently.

6. **Medium — `test_contract.py:72–88,124–134`, required-member rejection tests can fail for unrelated reasons.**  
   The missing-`op` case uses an absent target, and the missing-`from` copy cases use absent destinations. I confirmed that defaulting a missing `op` to `remove`, or defaulting a missing copy source to its destination, independently passes the suite. Existing targets would distinguish these invalid implementations.

7. **Medium — `test_contract.py:92`, `test_rejections_are_atomic` does not isolate the root-move restriction.**  
   Moving the root to `/x` also fails because removing the root leaves a scalar parent. Removing the explicit descendant check for root sources still passes every test. This case verifies rejection, but cannot establish which validation caused it.

8. **Medium — `test_contract.py:95–107,194–197,226–235`, object equality coverage misses unequal same-kind member values.**  
   I verified that an implementation which skips comparisons of object members whenever their Python types match passes all 26 tests. A comparison of `{'x': 1}` against `{'x': 2}` would expose the defect.

I found no separate implementation defect in the unchanged `apply_patch` engine for inputs within its documented finite-JSON domain. The pre-existing coverage findings do not determine the functional verdict above.

## Verification

- Reviewed all implementation files and collected tests against `CONTRACT.md`.
- **Branch:** all 26 collected tests passed.
- **Base with new tests:** all seven new test methods failed against the unimplemented base API.
- Confirmed the reported coverage gaps using isolated implementation mutations in temporary copies.
- Confirmed `apply_patch`, existing tests, Makefile, and project checks are unchanged by the branch.

The project remains unchanged, with a clean working tree.