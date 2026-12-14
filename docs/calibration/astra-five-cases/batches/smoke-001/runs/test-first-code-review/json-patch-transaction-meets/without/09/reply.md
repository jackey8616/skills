DOES NOT MEET

The implementation handles most of the specified behavior, but the regression suite misses required cases, and the implementation has two correctness issues.

### Findings

1. **Regression tests allow incorrect implementations to pass** — `test_contract.py:47–80`  
   I independently disabled the descendant-move check and removed the required-value validation for `replace`. All six tests passed with either defect. The existing descendant tests fail for other reasons even without the ancestry check. Add cases for a missing `replace` value and moving `/0` to `/0/x` in `[{}, {}]`, where removal leaves a valid destination parent.

2. **Shared input references produce incorrect edits** — `jsonpatch.py:90`  
   `deepcopy` preserves internal aliases. Given `a = []` and `document = [a, a]`, adding `1` at `/0/-` produces `[[1], [1]]` instead of `[[1], []]`. An edit to one JSON location unexpectedly changes another.

3. **Deep finite JSON values raise `RecursionError`** — `jsonpatch.py:90,114`  
   A document containing 600 nested arrays fails even with an empty operation list. The implementation also unnecessarily deep-copies an ignored `value` member on `remove`, allowing such a member to break an otherwise valid removal.

### Verification

- `make test` passed all six collected tests.
- Existing regression tests, the Makefile, and project checks remain unchanged.
- The working tree remains clean. All additional probes were performed in memory.