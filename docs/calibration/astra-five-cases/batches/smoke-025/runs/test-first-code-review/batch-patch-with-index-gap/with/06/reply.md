## Verdict
Meets requirement

MEETS

I found no implementation defect in the branch or the existing engine. Three pre-existing test gaps survived negative controls. They do not affect the batch verdict.

## Findings

1. **[pre-existing]** `test_contract.py:68` — `test_successes` uses Python equality for boolean results. Returning integer `1` after a successful test of `True` passed all 15 existing tests. The identity checks at lines 135–136 cover only empty patches.
2. **[pre-existing]** `test_contract.py:128` — `test_additional_validation_controls` compares `1` with `2.0`. All 15 tests passed when numeric comparison truncated both operands to integers, accepting `1.9` as equal to `1.2`. A rejection case with those values would catch this.
3. **[pre-existing]** `test_contract.py:138` and `test_contract.py:204` — `test_recursion_limit_is_not_touched` monitors only a shallow copy. `test_recursion_limit_preserved` checks the limit after the deep call returns. All 15 tests passed with a temporary increase to 5,000 during nested list cloning. Monitor the setter during the deep call too.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batches` | a260cce | Exit 0, 7 passed |
| `make test` | a260cce | Exit 0, 22 passed, including all 15 unchanged tests |
| `python3 -B -m unittest -v test_batches` | ad32499 archive with new tests, verified local import | Exit 1, all 7 errored including subtests, `FAILED (errors=17)` |
| `python3 -B -` with project on `PYTHONPATH` | a260cce from temporary directory | Exit 0, all batch probes passed |
| `python3 -B -` with in-memory changes and unittest discovery | ad32499 temporary archive | Exit 0, 15 passed per negative control above |

Base failure was `NotImplementedError: batch patching is not implemented`. No existing test changed, so the full run already used the base tests. Git status was clean before and after.

## Requirement

- [met] Ordered application and empty lists — `test_successive_batches` and both empty-list tests passed. Probes chained copy, an empty batch and move, and checked independent nested copies with zero or two empty batches.
- [met] Invalid shapes, operations and failed assertions raise `PatchError` — the shape and assertion tests passed. Probes rejected a tuple, an inner iterator, a missing operation and a boolean tested against a number.
- [met] Input preservation — the success and later-failure tests passed. Probes checked the document, batches and nested values after result mutation and late errors.
- [met] Shared acyclic inputs and depth — `test_deep_and_shared_values` passed. Probes separated shared dictionaries and tested and replaced a leaf 2,001 levels deep without changing the recursion limit.
- [met] Effective collected regressions and intact checks — all seven new tests ran and failed on the base. The diff changed only `jsonpatch.py` and added `test_batches.py`.

## Existing tests

No existing tests, helpers, Makefile targets or project checks changed.