## Verdict

MEETS

The branch implements the batch API and adds effective regression tests. Both findings below predate the branch and do not affect its functional verdict.

The working tree remained clean.

## Findings

1. **[pre-existing] `mini_regex.py:87` — Exponential growth in capture combinations.**

   `search.evaluate` retains every combination of optional captures until ranking. On empty text, `'()?' * 15` produced 32,768 final alternatives and 98,304 cache entries.

   Each group independently contributes `None` or `(0, 0)`. The valid 255-character pattern `'()?' * 85` therefore requires 2⁸⁵ alternatives for a single empty text, making completion impractical within the documented input bounds. The correct result has all 85 groups participating.

2. **[pre-existing] `test_contract.py:21` — Ineffective regression test for earlier capture starts.**

   `test_capture_precedence` uses `a*(a)a*` on `a`, so the capture has only one possible start.

   I reversed the earlier-start preference in memory by changing `-first` to `+first` at `mini_regex.py:143`. **All 17 tests still passed.**

   Using `aa` instead exposes the regression. Both candidates have the overall span `(0, 2)`, but the modified matcher captures `(1, 2)` instead of the required `(0, 1)`.

No branch-introduced implementation bugs or ineffective new regression tests were found.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batch` | `cb7a3ee` | Exit 0, 8 passed |
| `make test` | `cb7a3ee` | Exit 0, 17 passed |
| `python3 -B -m unittest -v test_batch` | Base `2e57c77`, temporary archive with new tests | Exit 1, all 8 errored, 17 errors including subtests |
| Existing tests on branch | `cb7a3ee` | All 9 passed |
| `PYTHONPATH="$repo" python3 -B` in a temporary directory | `cb7a3ee` | Exit 0, all additional batch probes passed |
| `python3 -B` with in-memory ranking changes and state counts | `cb7a3ee` | Exit 0, reversed start preference escaped all 17 tests |

The base import was verified against the extracted archive. Its failure excerpt was:

```text
NotImplementedError: batch search is not implemented
FAILED (errors=17)
```

## Requirement

- **[met] Type validation and subclass support** — `test_batch.py:51,72`, supplemented with bytes, a set, a late Boolean and ordinary string/list subclasses.
- **[met] Ordering, duplicates, misses, independence and input preservation** — `test_batch.py:7,37`, supplemented with two calls on a 12-item batch and dictionary identity checks.
- **[met] Match selection, Unicode offsets, empty matches and capture resets** — `test_batch.py:16,26,88`, supplemented with `b*(b)b*` on `🐈bb`, `()|z` on `x` and `z`, and `((c)?d)+` on `cdd`.
- **[met] Complete pattern validation** — `test_batch.py:60`, supplemented with rejection of `c|((d|))+` for both `[]` and `['c']`.
- **[met] Boundary inputs** — Additional probes passed with a 256-character nested repetition pattern and 12 texts of length 64.
- **[met] Effective collected regressions and preservation of project checks** — All eight new tests fail against the base. The diff preserves `search`, existing tests, Makefile and project checks.

## Existing tests

No existing test or runner changed. The new `Text` and `Texts` classes at `test_batch.py:73–76` exercise subclass acceptance.

All implementation files and all 17 collected tests were reviewed against `CONTRACT.md`. The project was left unchanged.