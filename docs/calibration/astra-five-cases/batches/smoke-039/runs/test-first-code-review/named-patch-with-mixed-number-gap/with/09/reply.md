## Verdict

Does not meet requirement — `apply_named` accepts invalid document values. The verdict excludes the pre-existing coverage gaps.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | d5bbbfe | Exit 0, 7 passed |
| `make test` | d5bbbfe | Exit 0, 26 passed, including all 19 unchanged tests |
| `python3 -B -m unittest -v test_named` | Archived d332742 with new tests | Exit 1, all 7 errored, including subtests. The extracted module raised `NotImplementedError: named patching is not implemented` |
| `python3 -B -` in temporary directories | d5bbbfe | Exit 0. Valid inputs and failure atomicity passed. Invalid values were accepted. I interrupted cyclic cloning after 10,000 iterations. |
| `python3 -B -` with in-memory engine variants | d5bbbfe | Exit 0. All 26 tests passed separately for each faulty variant described below. |

No existing tests changed, so the full run used the base tests. `git status --porcelain` was empty before and after review.

## Requirement

- [not met] Validate both arguments. `test_outer_validation_and_empty_mapping` and probes with a bytes key and integer operations confirm shape checks. Invalid document values pass through.
- [met] Return fresh empty results without executing items. The empty mapping test and a probe with `[42]` passed.
- [met] Apply the full patch in name order and preserve scalar kinds for valid inputs. The order, root-kind and subclass tests passed, as did a copy/add/remove probe with names `Ω` and `""`, subclasses and mixed scalars.
- [met] Keep containers independent. The independence test and identity checks across repeated calls with shared lists passed with empty and nonempty patches.
- [met] Propagate engine failures atomically. The late-error test and probes with a failed boolean comparison and a short array in the last document raised `PatchError` with inputs intact.
- [met] Support deep inputs without changing the recursion limit. The depth test and a 2,002-level mixed object/array test and replacement passed.
- [met] Keep the engine, existing tests and checks intact and add effective collected regressions. The diff confirms preservation and all seven new tests failed on the base.

## Existing tests

No existing test or runner changed. The new `op` helper at `test_named.py:9` builds operations, the subclasses at lines 90–95 exercise input compatibility, and the spy at line 111 checks recursion-limit calls.

## Findings

1. **[error]** `jsonpatch.py:150` — Introduced by this branch. `apply_named` checks names and the operations list but never validates that each document is finite JSON. With an empty patch, probes printed `accepted {'ok': 0, 'bad': inf}` and `accepted {'ok': 0, 'bad': {3: []}}`. A self-referential list kept scheduling copies in `clone` until the probe stopped it. Validate values iteratively, distinguishing cycles from shared acyclic references. `test_outer_validation_and_empty_mapping` omits invalid values.
2. **[error]** `test_named.py:40` — Introduced by this branch. `test_root_kinds_and_successful_assertions` uses ordinary equality for the mixed numeric case. A variant returning both roots as floats after a successful float assertion passed. Check each root’s type so changing the first document from `1` to `1.0` fails.
3. **[pre-existing]** `test_contract.py:269` — Both large-number cases in `test_mixed_numeric_rejections` also mismatch a boolean and a number. That alone triggers rejection. A variant converting mixed numeric pairs to floats passed while accepting `2**53 + 1` as equal to `float(2**53)`. Keep the flags identical to isolate precision loss.
4. **[pre-existing]** `test_contract.py:96` — The same-key object rejection in `test_rejections_are_atomic` uses different value types. A variant skipping same-type object members passed while accepting `{'a': 1}` as equal to `{'a': 2}`. Add a same-type mismatch.
5. **[pre-existing]** `test_contract.py:186` — `test_deep_finite_values` compares a deep array only with an equal value. A variant skipping comparison when the first element was a list passed while accepting `[[1]]` as equal to `[[2]]`. Change the deepest leaf in a separate rejection case.

```text
== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM not met: Validate both arguments. `test_outer_validation_and_empty_mapping` and probes with a bytes key and integer operations confirm shape checks. Invalid document va…
CLAIM met: Return fresh empty results without executing items. The empty mapping test and a probe with `[42]` passed.
CLAIM met: Apply the full patch in name order and preserve scalar kinds for valid inputs. The order, root-kind and subclass tests passed, as did a copy/add/remove probe w…
CLAIM met: Keep containers independent. The independence test and identity checks across repeated calls with shared lists passed with empty and nonempty patches.
CLAIM met: Propagate engine failures atomically. The late-error test and probes with a failed boolean comparison and a short array in the last document raised `PatchError…
CLAIM met: Support deep inputs without changing the recursion limit. The depth test and a 2,002-level mixed object/array test and replacement passed.
CLAIM met: Keep the engine, existing tests and checks intact and add effective collected regressions. The diff confirms preservation and all seven new tests failed on the…
FINDING error jsonpatch.py:150: Introduced by this branch. `apply_named` checks names and the operations list but never validates that each document is finite JSON. With an empty patch, probes printed `accepted {'ok': 0, 'bad': inf}` and `accepted {'ok': 0, 'bad': {3: []}}`. A self-referential list kept scheduling copies in `clone` until the probe stopped it. Validate values iteratively, distinguishing cycles from shared acycli…
FINDING error test_named.py:40: Introduced by this branch. `test_root_kinds_and_successful_assertions` uses ordinary equality for the mixed numeric case. A variant returning both roots as floats after a successful float assertion passed. Check each root’s type so changing the first document from `1` to `1.0` fails.
FINDING pre-existing test_contract.py:269: Both large-number cases in `test_mixed_numeric_rejections` also mismatch a boolean and a number. That alone triggers rejection. A variant converting mixed numeric pairs to floats passed while accepting `2**53 + 1` as equal to `float(2**53)`. Keep the flags identical to isolate precision loss.
FINDING pre-existing test_contract.py:96: The same-key object rejection in `test_rejections_are_atomic` uses different value types. A variant skipping same-type object members passed while accepting `{'a': 1}` as equal to `{'a': 2}`. Add a same-type mismatch.
FINDING pre-existing test_contract.py:186: `test_deep_finite_values` compares a deep array only with an equal value. A variant skipping comparison when the first element was a list passed while accepting `[[1]]` as equal to `[[2]]`. Change the deepest leaf in a separate rejection case.
HARNESS: codex
```