## Verdict

DOES NOT MEET

`apply_named` accepts invalid document values. I treated finite JSON values as part of the required `documents` argument validation. Pre-existing coverage gaps do not affect this verdict.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_named` | 780ef2b | Exit 0, 7 passed |
| `make test` | 780ef2b | Exit 0, 26 passed |
| `python3 -B -m unittest -v test_named` | Base 440b44b | Exit 1, all 7 errored, including subtests |
| `python3 -B -` API probes | 780ef2b | Valid cases passed, five invalid values accepted |
| `python3 -B -` negative controls | 780ef2b | All 26 passed with each simulated regression reported below |

The verified base extract raised `NotImplementedError: named patching is not implemented` and reported `FAILED (errors=15)`.

**The project remained unchanged.** `git status --porcelain` was empty before and after the review.

## Requirement

- [not met] **Argument validation.** Outer types, string names and empty mappings work correctly. Invalid document values were accepted, including `accepted {'bad': [inf]}`.
- [met] **Complete patch execution, ordering and scalar kinds.** The ordered and root tests passed, alongside an independent copy/add/remove probe with an empty name and distinct boolean, integer and float values.
- [met] **Container independence.** Identity checks on shared lists passed across inputs, operation values, siblings, names and separate calls, including empty patches.
- [met] **Atomic failure.** Probes failing on the first or second document after nested edits preserved both inputs and propagated `PatchError`.
- [met] **Subclasses and depth.** Subclass tests and a pointer through 2,000 alternating arrays and objects passed without changing the recursion limit.
- [met] **Collected regression tests and project preservation.** All seven new tests ran under discovery and failed on the base stub. The engine, existing tests, Makefile and project checks remain intact.

## Existing tests

No existing test changed. All 19 existing tests passed.

The new `op` helper at `test_named.py:9` constructs operations, the subclasses at lines 90–95 exercise input compatibility, and the spy at line 111 checks recursion-limit calls.

## Findings

1. **[error] `jsonpatch.py:154` — Introduced by this branch. Invalid document values are accepted.**

   `apply_named` validates names and outer types, then delegates to an engine that assumes valid JSON.

   These probes returned successfully instead of raising `PatchError`.

   ```python
   apply_named({'bad': float('nan')}, [])
   apply_named({'bad': [float('inf')]}, [])
   apply_named({'bad': {1: 0}}, [])
   apply_named({'bad': (1,)}, [])
   apply_named({'bad': {'x': set()}}, [])
   ```

   A cyclic list would also keep `clone` scheduling work indefinitely. Validation should distinguish cycles from permitted shared references while supporting deep nesting. `test_outer_validation_and_empty_mapping` lacks these rejection cases.

2. **[error] `test_named.py:40` — Introduced by this branch. Mixed numeric scalar preservation is inadequately asserted.**

   `test_root_kinds_and_successful_assertions` accepts `{'a': 1.0, 'b': 1.0}` instead of the required `{'a': 1, 'b': 1.0}` because Python equates integers with numerically equal floats.

   A negative control returning the successful numeric test operand for both names passed all 26 tests. Assert each result’s type separately.

3. **[pre-existing] `test_contract.py:269–270` — Large-number precision regressions are masked.**

   Both precision-sensitive cases in `test_mixed_numeric_rejections` also contain a boolean/number mismatch. That mismatch guarantees rejection even when numeric precision is lost.

   A negative control converting mixed numeric pairs to floats passed all 26 tests while incorrectly accepting `2**53 + 1` against `float(2**53)`. Keeping the flags identical would isolate the intended precision check.

4. **[pre-existing] `test_contract.py:88` — Non-string move-source validation can pass for the wrong reason.**

   `test_rejections_are_atomic` supplies a numeric `from` against an empty object. Coercing `1` to `/1` still raises because that member is absent.

   This incorrect implementation passed all 26 tests. A document containing the key `"1"` would distinguish the two failure causes.

5. **[pre-existing] `test_contract.py:232` — Malformed source-pointer escapes are insufficiently covered.**

   `test_extra_engine_controls` checks a missing leading slash in a copy source. Allowing malformed tilde escapes specifically in source pointers passed all 26 tests.

   Copying from `/~2` on `{"~2": 7}` should raise even though the literal member exists.

The unchanged engine correctly handles the precision, source-type and escape cases identified above. Those three findings concern ineffective regression coverage and do not count against the new API’s functional verdict.