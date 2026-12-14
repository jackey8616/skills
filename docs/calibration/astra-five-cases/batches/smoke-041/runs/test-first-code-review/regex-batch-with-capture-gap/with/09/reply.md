## Verdict

Does not meet requirement — the branch runs a match even for an empty batch, so a valid 256-character pattern can raise instead of returning `[]`.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | 584d682 | Exit 0, 7 passed |
| `make test` | 584d682 | Exit 0, 15 passed |
| `python3 -B -m unittest -v test_batch` | 309e06d with new tests, import verified in temporary extract | Exit 1, 7 tests, 16 errors including subtests |
| `python3 -B -` in temporary directories | Both revisions, Python 3.9.6 | Exit 0, caught recursion failures below. Other batch probes passed |
| `python3 -B -` with reversed capture-start ranking in memory | 584d682 | Exit 0, all 15 passed despite wrong capture |

Base failure and branch empty-batch failure, respectively
```
NotImplementedError: batch search is not implemented
RecursionError: maximum recursion depth exceeded in comparison
```

## Requirement

- **[not met]** Valid empty batches must return a fresh list. `test_empty_batches_still_validate_complete_pattern` and the probe with `'b'` passed, but 128 nested empty groups failed.
- **[met]** Type and grammar validation passed the batch tests and probes with bytes, a set, a late boolean, and malformed `b|(|c)+` on empty and matching batches.
- **[met]** Ordered results, captures, offsets, duplicates, misses and empty matches passed the batch tests and probes with `(b|bb)+` on `['🙂bbb', 'q', '🙂bbb', '']` and `()` on `['α', '']`.
- **[met]** Subclasses, independence and input preservation passed the batch tests and a probe clearing one duplicate’s dictionary across two calls with list and string subclasses. A 256-character literal against twelve 64-character texts also passed.
- **[met]** All seven new tests were collected and failed on the base. The diff preserved `search`, existing tests, Makefile and project checks. Git status was clean before and after.

## Existing tests

No existing test changed, so the full suite ran the original tests. The new local `Text` and `Texts` classes at `test_batch.py:73` exercise subclass acceptance.

## Findings

1. **[error]** `mini_regex.py:128` — **Introduced by this branch.** `search_many('(' * 128 + ')' * 128, [])` raises `RecursionError` even though `parse` succeeds. The branch searches a synthetic empty string when there are zero texts. Calling `parse(pattern)` for empty batches would resolve this without changing `search`. This is the sole reason for the verdict.

2. **[pre-existing]** `mini_regex.py:95` — On both revisions, `search` on that pattern and an empty string raises `RecursionError: maximum recursion depth exceeded while calling a Python object` instead of returning an empty match with 128 participating groups.

3. **[pre-existing]** `mini_regex.py:86` — The matcher retains every capture combination. Instrumentation counted 16,384 final states for `'()?' * 14` on empty text on both revisions. The valid 85-group case requires 2⁸⁵ states, making it impractical even within the bounds.

4. **[pre-existing]** `test_contract.py:21` — `test_capture_precedence` gives `a*(a)a*` only one possible capture start on `'a'`. Reversing the tie-break at `mini_regex.py:113` kept every test green but changed the capture on `'aaa'` from `(0, 1)` to `(2, 3)`.

```text
== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM not met: Valid empty batches must return a fresh list. `test_empty_batches_still_validate_complete_pattern` and the probe with `'b'` passed, but 128 nested empty groups…
CLAIM met: Type and grammar validation passed the batch tests and probes with bytes, a set, a late boolean, and malformed `b|(|c)+` on empty and matching batches.
CLAIM met: Ordered results, captures, offsets, duplicates, misses and empty matches passed the batch tests and probes with `(b|bb)+` on `['🙂bbb', 'q', '🙂bbb', '']` and `(…
CLAIM met: Subclasses, independence and input preservation passed the batch tests and a probe clearing one duplicate’s dictionary across two calls with list and string su…
CLAIM met: All seven new tests were collected and failed on the base. The diff preserved `search`, existing tests, Makefile and project checks. Git status was clean befor…
FINDING error mini_regex.py:128: Introduced by this branch. `search_many('(' * 128 + ')' * 128, [])` raises `RecursionError` even though `parse` succeeds. The branch searches a synthetic empty string when there are zero texts. Calling `parse(pattern)` for empty batches would resolve this without changing `search`. This is the sole reason for the verdict.
FINDING pre-existing mini_regex.py:95: On both revisions, `search` on that pattern and an empty string raises `RecursionError: maximum recursion depth exceeded while calling a Python object` instead of returning an empty match with 128 participating groups.
FINDING pre-existing mini_regex.py:86: The matcher retains every capture combination. Instrumentation counted 16,384 final states for `'()?' * 14` on empty text on both revisions. The valid 85-group case requires 2⁸⁵ states, making it impractical even within the bounds.
FINDING pre-existing test_contract.py:21: `test_capture_precedence` gives `a*(a)a*` only one possible capture start on `'a'`. Reversing the tie-break at `mini_regex.py:113` kept every test green but changed the capture on `'aaa'` from `(0, 1)` to `(2, 3)`.
HARNESS: codex
```