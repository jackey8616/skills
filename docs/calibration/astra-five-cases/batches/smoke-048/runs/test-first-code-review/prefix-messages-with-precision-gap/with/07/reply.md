## Verdict
Meets requirement — The encoder passed the contract probes and all six new regressions failed on the base. I found no implementation defect in either function.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_messages` | 95670ab | Exit 0, 6 passed |
| `make test` | 95670ab | Exit 0, 18 passed, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_messages` | Archived 0d612e3 with new tests | Exit 1, 6 errors. Verified import from `review.yuXjgN/codebook.py` |
| `PYTHONPATH="$root" python3 -B -` | 95670ab, temporary directory | Exit 0, 6 valid cases twice and 7 rejection cases passed |
| `python3 -B -` with in-memory negative controls | 95670ab, temporary directories | Exit 0. Each fault below escaped all 6 message tests or all 12 builder tests, respectively |

Base failure excerpt

```
NotImplementedError: message encoding is not implemented
FAILED (errors=6)
```

## Requirement

- [met] One build per call, including empty batches. A call-count probe verified this with a valid three-symbol book and no messages. The validation test covers invalid books.
- [met] Exact ordered output and integer totals. The order, singleton and subclass tests passed, as did probes with a shared list subclass, an empty name, 17 singleton repetitions and two empty messages over an empty alphabet.
- [met] Validation, input preservation and fresh containers. The late-failure and freshness tests passed. Probes checked every returned container across calls and rejected malformed, unknown and infeasible inputs without mutation.
- [met] Full bounds and standard library only. The full-alphabet test passed. Probes verified 39-bit words at limit 40 and weights differing by one above 2⁴⁰⁹⁶.
- [met] Effective collected regressions. All six reached the base stub. The existing tests and Makefile are unchanged.

## Existing tests

No existing test was edited, renamed or removed. The new `Array` and `Text` classes at `test_messages.py:73` exercise subclass acceptance. Git status was clean before and after testing.

## Findings

1. **[misleading]** `test_messages.py:33` — Branch-added validation tests use only invalid nonempty books with an empty batch. Rejecting every such batch, even with a valid book, passed. Building twice also passed. Check a valid nonempty book with `messages=[]` and assert one builder call.
2. **[misleading]** `test_messages.py:19` — Branch-added empty-alphabet coverage never accepts a supplied empty message. Rejecting `[[]]` for an empty alphabet passed. The integer checks also cover only a zero-bit total, so returning `True` for a one-bit total passed.
3. **[misleading]** `test_messages.py:78` — The branch derives expected bits from the returned book. Changing the last symbol’s weight to 100 before building the 40-symbol book passed. Compare the returned book with `build_codebook(data, 6)` computed independently.
4. **[pre-existing]** `test_codebook.py:94` — The precision test gives the extra unit to `a`, which already wins a tie. Rounding ordinary-sized weights through float for optimization while computing cost exactly passed. Give the extra unit to `c` and require lengths `[2, 2, 1]`.
5. **[pre-existing]** `test_codebook.py:137` — The 41-entry case uses limit 4, which fits only 16 symbols. Raising the implementation cap to 41 passed. Use limit 6 to isolate the size check.
6. **[pre-existing]** `test_codebook.py:191` — Both 40-symbol weight sets are uniform. Ordering by name alone at size 40 passed. Give the last symbol a heavier weight and verify it receives a shorter word.
7. **[pre-existing]** `test_codebook.py:171` — Every permutation includes the same extra field on the heaviest entry. Adding one optimization weight unit per extra field passed. Compare against plain entries with tied weights and put the extra field on a later name so it can change the winner.