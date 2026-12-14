## Verdict
Does not meet requirement

DOES NOT MEET

Only the branch’s unnecessary search on an empty batch affects this verdict. Calling `parse(pattern)` for empty batches would address it without changing `search`.

## Findings
1. **[error]** `mini_regex.py:128` — Introduced by this branch. For `p = '(' * 128 + ')' * 128`, parsing succeeds but `search_many(p, [])` raises `RecursionError` instead of returning `[]`. The wrapper searches a string the caller never supplied.
2. **[pre-existing]** `mini_regex.py:95` — On Python 3.9.6, recursive matching makes `search(p, '')` exceed the default recursion limit on both revisions. The expected result has span `(0, 0)` and 128 empty captures.
3. **[pre-existing]** `mini_regex.py:86` — `search` retains exponentially many capture combinations. Matching `'()?' * 12` against empty text produced 4,096 alternatives. The valid 85-group version requires 2⁸⁵. The new validation call incurs this cost even for zero texts.
4. **[pre-existing]** `test_contract.py:21` — `test_capture_precedence` uses only one possible capture start for `a*(a)a*` on `'a'`. Reversing the earlier-start tie-break passed all 15 tests. On `'aaa'` that change selects `(2, 3)` instead of `(0, 1)`.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | f6d2f4d | Exit 0, 7 passed |
| `make test` | f6d2f4d | Exit 0, 15 passed |
| Same batch command in verified base archive | 48e9f55 | Exit 1, 7 tests, `FAILED (errors=16)` with `NotImplementedError: batch search is not implemented` |
| `python3 -` in temporary directories, type, grammar, capture, identity and profiling probes plus in-memory tie-break reversal | f6d2f4d | Exit 0, assertions passed, 15 tests passed with reversed rule |
| `python3 -` comparing nested groups | Both revisions | Exit 0, caught `RecursionError` from both single searches |
| `python3 -` asserting `search_many(p, []) == []` | f6d2f4d | Exit 1, `RecursionError: maximum recursion depth exceeded in comparison` |

## Requirement

- [not met] Valid empty batches return fresh lists after validation. The collected test covers simpler patterns and misses the nesting failure.
- [met] Type and grammar validation. Batch tests and probes covered subclasses, bytes, sets, late invalid elements and `x|(y|)+` with zero texts or an initial match.
- [met] Ordered independent results and unchanged inputs. Batch tests and repeated calls with `a*(a)a*` on `['🙂aaa', 'b', '🙂aaa', 'a']` verified duplicates, misses, offsets, captures and distinct dictionaries. `()|z` verified empty matches.
- [met] All seven new tests were collected and failed against the base stub.

## Existing tests

No existing tests, checks, Makefile or single-search code changed. The full suite ran the original eight tests. Git status was clean before and after.

```text
== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM not met: Valid empty batches return fresh lists after validation. The collected test covers simpler patterns and misses the nesting failure.
CLAIM met: Type and grammar validation. Batch tests and probes covered subclasses, bytes, sets, late invalid elements and `x|(y|)+` with zero texts or an initial match.
CLAIM met: Ordered independent results and unchanged inputs. Batch tests and repeated calls with `a*(a)a*` on `['🙂aaa', 'b', '🙂aaa', 'a']` verified duplicates, misses, of…
CLAIM met: All seven new tests were collected and failed against the base stub.
FINDING error mini_regex.py:128: Introduced by this branch. For `p = '(' * 128 + ')' * 128`, parsing succeeds but `search_many(p, [])` raises `RecursionError` instead of returning `[]`. The wrapper searches a string the caller never supplied.
FINDING pre-existing mini_regex.py:95: On Python 3.9.6, recursive matching makes `search(p, '')` exceed the default recursion limit on both revisions. The expected result has span `(0, 0)` and 128 empty captures.
FINDING pre-existing mini_regex.py:86: `search` retains exponentially many capture combinations. Matching `'()?' * 12` against empty text produced 4,096 alternatives. The valid 85-group version requires 2⁸⁵. The new validation call incurs this cost even for zero texts.
FINDING pre-existing test_contract.py:21: `test_capture_precedence` uses only one possible capture start for `a*(a)a*` on `'a'`. Reversing the earlier-start tie-break passed all 15 tests. On `'aaa'` that change selects `(2, 3)` instead of `(0, 1)`.
HARNESS: codex
```