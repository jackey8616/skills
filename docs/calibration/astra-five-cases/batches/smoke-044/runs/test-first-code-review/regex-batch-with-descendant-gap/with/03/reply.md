## Verdict

Meets requirement — the two findings predate this branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | 5cda5f1 | Exit 0, 8 passed |
| `make test` | 5cda5f1 | Exit 0, 20 passed |
| `python3 -B -m unittest -v test_batch` | af166db with new tests | Exit 1, all 8 errored including subtests, `FAILED (errors=17)` |
| `python3 -B -` batch probes | 5cda5f1 | Exit 0, all passed |
| `python3 -B -` profiling and capture-reset negative control | 5cda5f1 in a temporary directory | Exit 0, all 20 tests passed even with the defect injected |

The base imported `review.lRbjjO/mini_regex.py` and raised `NotImplementedError: batch search is not implemented`. No existing test changed, so the full suite already ran the base tests against the branch.

## Requirement

- [met] Type and grammar validation. The batch validation tests and probes covered subclasses, bytes, a set, a late invalid item and `x|((x|))+` with both an empty batch and a matching first text.
- [met] Ordered per-text results. The batch matching tests and probes with `b*(b)b*` on duplicate `🌈bbb` strings and `()|z` verified offsets, capture ties, misses and empty matches.
- [met] Fresh lists, independent dictionaries and unchanged inputs. The independence test and two probe calls produced six distinct match dictionaries across the calls. Empty lists were also fresh.
- [met] The bounds tests and a 256-character pattern with 127 nested captures over twelve 64-character texts passed. All eight collected regressions failed on the base.

## Existing tests

The branch left all existing tests, `search`, the Makefile and project checks intact. Git status was clean before and after testing.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search` retains every combination of optional captures until ranking. On empty text, `'()?' * n` produced 256, 4,096 and 65,536 ranking calls for 8, 12 and 16 groups. The valid 255-character case with 85 groups would require 2⁸⁵ final candidates for one empty match, making completion impractical. The batch API inherits this limitation.
2. **[pre-existing]** `test_contract.py:45` — In `test_last_iteration_resets_nested_groups`, `(((a))?b)+` on `bb` never populates the deepest capture. All 20 tests still passed when I limited clearing to the current group and the next capture. On `abb` that defect returned `((2, 3), None, (0, 1))` instead of `((2, 3), None, None)`. Using `abb` would exercise the reset.