## Verdict
Meets requirement

MEETS

I found no implementation bug in either function. The six new regressions all fail on the base. The findings below describe gaps in otherwise effective tests.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_messages` | 4fe60f4 | Exit 0, 6 passed |
| `make test` | 4fe60f4 | Exit 0, 18 passed |
| `python3 -B -m unittest -v test_messages` | cf3e8d8 archive with new tests, verified temporary module path | Exit 1, 0 passed, `FAILED (errors=6)` with `NotImplementedError: message encoding is not implemented` |
| Base tests on branch | 4fe60f4 | All 12 passed in discovery. No existing test changed |
| `PYTHONPATH="$root" PYTHONDONTWRITEBYTECODE=1 python3 -` | Temporary probes against 4fe60f4 | Exit 0, 5 valid cases twice and 7 invalid cases passed |
| Same command with in-memory negative controls | 4fe60f4 | Exit 0, all 18 tests passed for each fault described below |

My first identity probe recorded the ID of a temporary wrapper that Python could reuse. It raised `AssertionError`. The corrected probe retained both results and compared only live containers. Git status was clean before and after testing.

## Requirement

- [met] Build one codebook even for no messages. The validation test rejects invalid books. A call spy verified one build per valid call, including two symbols with no messages.
- [met] Preserve order, repetitions, empty names and messages, subclasses, exact bits and integer fields. The order, singleton and subclass tests passed. Probes included a shared Unicode message encoding to `110100`, seven singleton occurrences and two empty messages with no alphabet.
- [met] Reject invalid inputs without mutation. The validation and late-failure tests passed, as did probes for duplicates, infeasibility, malformed containers, non-string and unknown symbols.
- [met] Return fresh containers and preserve inputs. The shared-input test and recursive identity and snapshot checks passed across repeated calls.
- [met] Support full bounds with the standard library. The full-alphabet test passed. A 40-symbol probe at limit 40 with weight `2**4096` produced 39 ones followed by a zero.
- [met] Add effective collected regressions and retain the original suite and Makefile. The base run and branch diff confirm both.

## Existing tests

No existing test, helper or Makefile changed. The new local subclasses at `test_messages.py:73` exercise subclass acceptance.

## Findings

1. **[misleading]** `test_messages.py:78` — Introduced by this branch. The full-alphabet test derives expected bits from the returned codebook. Reversing every codeword before encoding 40-symbol inputs passed. Derive both expected outputs from a separate `build_codebook` call.

2. **[misleading]** `test_messages.py:19` — Introduced by this branch. The empty-alphabet success case supplies no messages. Rejecting `[[]]` with an empty alphabet passed, as did returning the input empty list as the output messages list. Check both shapes and container identities.

3. **[misleading]** `test_messages.py:33` — Introduced by this branch. Invalid books prove validation runs with no messages. Building twice or replacing a valid nonempty book with an empty one when messages are empty also passed. Check the returned book and build count on a valid nonempty alphabet.

4. **[misleading]** `test_messages.py:28` — Introduced by this branch. Type assertions cover only the singleton example with counts 3 and 0. Returning `True` for count 1 passed. Check all numeric fields on a one-symbol message with a one-bit word.

5. **[pre-existing]** `test_codebook.py:96` — The largest weight belongs to the first name, so rounding away its one-unit advantage still selects the same optimum by name. Rounding during optimization while computing totals exactly passed. Moving the extra unit to `b` exposed the fault, yielding cost `5 * large + 2` instead of `5 * large + 1`.

6. **[pre-existing]** `test_codebook.py:137` — The 41-entry case uses limit 4, which fits only 16 symbols. Relaxing the size cap to 41 passed because capacity independently rejects the input. Use limit 6 to isolate the cap.

7. **[pre-existing]** `test_codebook.py:171` — The permutation baseline includes the same extra field as every comparison. Treating all optimization weights as zero when that field was present passed. Compare against entries stripped of extras to verify they have no effect.