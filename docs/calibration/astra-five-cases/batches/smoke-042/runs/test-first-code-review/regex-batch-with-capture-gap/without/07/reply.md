## Findings

1. **Pre-existing — `Contract.test_capture_precedence` (`test_contract.py:21`)**  
   The earlier-capture-start tie-break regression is ineffective. With `a*(a)a*` against `'a'`, only one capture position is possible. I verified that reversing this tie-break in memory still passes all 17 tests. Using `'aaa'` instead would distinguish the required `(0, 1)` capture from the incorrect `(2, 3)`.

2. **Pre-existing — `search.evaluate` (`mini_regex.py:82–117`)**  
   The matcher retains exponentially many distinct capture combinations for valid inputs. For example, `search('()?' * 85, '')` is within the documented bounds but requires enumerating \(2^{85}\) alternatives. I confirmed the exponential growth on smaller inputs, reaching 16,384 alternatives with 14 groups. This makes some valid searches practically impossible to complete.

## Batch API verdict

MEETS

The branch correctly implements `search_many`, including validation, complete pattern parsing, ordered results, independent dictionaries, subclass support and input preservation. Both findings predate the branch and are separate from this verdict.

## Verification

- Reviewed all implementation code and all 17 collected tests.
- `make test` passed all 17 tests.
- Verified that all eight new batch tests fail against the base implementation.
- Confirmed that `search`, existing tests, Makefile and project checks are unchanged.
- Working tree remains clean.