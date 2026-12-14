## Verdict

MEETS

The branch implements the batch API and adds eight effective regression tests. Both findings predate the branch and do not affect this functional verdict.

## Findings

1. **[pre-existing] `mini_regex.py:87` — Exponential memory consumption on valid patterns.**  
   `search.evaluate` retains every distinct capture tuple until ranking. On empty text, each optional empty group doubles the possibilities because `None` and `(0, 0)` are distinct.

   Measured peak memory on the base revision:

   | Pattern | Peak memory |
   |---|---:|
   | `'()?' * 8` | 0.42 MB |
   | `'()?' * 10` | 1.60 MB |
   | `'()?' * 12` | 6.48 MB |

   The valid 255-character pattern `'()?' * 85` requires 2⁸⁵ final states, making completion impractical. The branch inherits this behavior from the unchanged matcher.

2. **[pre-existing] `test_contract.py:110` — Ineffective regression coverage for the earlier-capture tie-break.**  
   `test_capture_length_before_start` correctly checks that a longer capture beats an earlier one. However, no collected test distinguishes equal-length captures by start.

   Changing `-first` to `first` in `search.rank` in memory left **all 19 tests passing**, despite reversing a documented selection rule.

   For `search('a*(a)a*', 'aa')`:

   | | Capture groups |
   |---|---|
   | Required | `((0, 1),)` |
   | Altered matcher | `((1, 2),)` |

   The unmodified implementation returns the correct result. The defect is in regression coverage.

**No implementation bugs or ineffective regression tests introduced by this branch were found.**

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batch` | `b925872` | Exit 0, 8 passed |
| `make test` | `b925872` | Exit 0, 19 passed |
| `python3 -B -m unittest -v test_batch` | Base `7505a19` | Exit 1, all 8 errored |
| `python3 -B -` with independent API probes | `b925872` | Exit 0, all passed |
| `python3 -B -` with in-memory ranking mutations | `b925872` | Reversed start preference survived all 19 tests |
| `python3 -B -` with `tracemalloc` | Both revisions | Confirmed exponential memory growth |

The new tests ran against a verified, isolated base extract and produced:

```text
NotImplementedError: batch search is not implemented
Ran 8 tests in 0.001s
FAILED (errors=17)
```

The error count includes subtests.

## Requirement

| Status | Claim | Evidence |
|---|---|---|
| Met | Input validation and subclass support | Type tests and independent subclass, bytes and invalid-container probes |
| Met | Complete pattern validation | Empty and nonempty batch tests, plus malformed alternative `x\|((z\|))+` |
| Met | Order, duplicates, misses and empty matches | Explicit expected-result tests and additional Unicode probes |
| Met | Capture selection, reset and offsets | Capture tests and independent `λ*(λ)λ*` probe |
| Met | Fresh lists and independent match dictionaries | Identity assertions and mutation probes across duplicate entries and calls |
| Met | Input preservation | Successful and exceptional call assertions |
| Met | Supported input bounds | Full-size and deeply nested pattern tests |
| Met | Effective collected regressions | All eight new tests fail on the base |
| Met | Existing implementation and checks preserved | Verified branch diff |

## Existing tests

All 11 existing tests were preserved and passed. No existing test, helper, Makefile target or project check changed. The new `Text` and `Texts` subclasses at `test_batch.py:73` exercise the required subclass support.

**Workspace unchanged.** Git status was clean before and after the review. All additional probes and negative controls ran outside the project.