## Verdict

Does not meet requirement — `apply_named` accepts invalid document values. The inherited numeric test gap does not affect this verdict.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_named` | `9c0b2b9` | Exit 0, 7 passed |
| `make test` | `9c0b2b9` | Exit 0, 26 passed |
| `python3 -B -m unittest -v test_named` | Archived base `c8a94f6` with new tests | Exit 1, all 7 errored. Verified the extracted module raised `NotImplementedError: named patching is not implemented` |
| `python3 -B -` in temporary directories | `9c0b2b9` | Exit 0, valid cases passed, five invalid values accepted. Both isolated faulty implementations passed 26/26 tests each. |

No existing test changed, so the full run included the original suite. **Git status was clean before and after.**

## Requirement

- **[not met]** Reject invalid documents. `test_outer_validation_and_empty_mapping` checks names and outer types but misses invalid values. See finding 1.
- **[met]** Validate operations and skip individual items for empty mappings. The same test and probes with `False` and `[42]` confirmed rejection and fresh empty results respectively.
- **[met]** Apply the complete patch in name order and preserve scalar kinds. The order and root tests passed, as did a Unicode and empty-name probe moving a boolean past integer and float zeros.
- **[met]** Keep containers independent and failures atomic. The independence and late-error tests passed, including additional probes sharing one list across names, siblings and operation values, then failing a later assertion or document.
- **[met]** Support subclasses and deep nesting. The subclass and depth tests passed, plus a 4,200-container mixed array and object probe with no recursion-limit calls.
- **[met]** Add collected regressions that fail on base and preserve the engine and checks. All seven failed on base. The diff only replaces the stub and adds `test_named.py`.

## Existing tests

No existing tests changed. The new `op` helper at `test_named.py:9` builds operations, and the mock at `test_named.py:111` checks recursion-limit calls.

## Findings

1. **[error] `jsonpatch.py:150` — Introduced by this branch.** `apply_named` validates names but delegates values to `clone`, which assumes valid JSON. The probe returned `accepted {'ok': None, 'bad': inf}` and `accepted {'ok': None, 'bad': [nan]}`. Nested integer keys, tuples and bytearrays also passed. Cyclic lists would keep adding work in `clone`. Validate values iteratively before patching, allowing shared acyclic containers. Add rejection cases to `test_outer_validation_and_empty_mapping`.

2. **[error] `test_named.py:40` — Introduced by this branch.** `test_root_kinds_and_successful_assertions` uses plain equality in the one case where the root and assertion operand have different numeric types. Returning the assertion operand for every successful root test yielded `{'a': 1.0, 'b': 1.0}` and passed the suite. Assert each result’s type here.

3. **[pre-existing] `test_contract.py:269` — Predates this branch.** The first two cases in `test_mixed_numeric_rejections` also mismatch booleans and numbers. `equal` checks those last elements first and exits before comparing the large numbers. Converting mixed numeric pairs to floats incorrectly equated `2**53 + 1` with `float(2**53)` while all tests passed. Keep the flags identical to isolate precision loss.