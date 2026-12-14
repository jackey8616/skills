## Verdict
Meets requirement — `render` passed the functional checks, and all six new tests failed on the base stub.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_render` | 938fc1d | 6 passed, exit 0 |
| `make test` | 938fc1d | 16 passed, exit 0, including all 10 unchanged tests |
| `python3 -B -m unittest -v test_render` | df56685 archive with new tests | 6 ran, exit 1. Imported the archived module. `NotImplementedError: rendering is not implemented` and `FAILED (errors=36)` including subtests |
| `python3 -B -` in a temporary directory | 938fc1d | 9 valid and 9 invalid probes passed, exit 0 |
| `python3 -B -` with in-memory variants | 938fc1d | Exit 0. Each faulty variant described below passed all 10 existing tests or all 6 new tests in its respective suite. |

## Requirement

- [met] All three projections preserve order, opaque strings and empty values. `test_every_projection_and_opaque_lines` and `test_empty_chunks_and_payloads` passed, as did probes with shared 180-element payloads, embedded newlines, Unicode and NUL.
- [met] Invalid sides, containers, tags, arities and payloads raise `MergeError`. The three validation tests passed. Probes included a list-shaped chunk and a later invalid element in an unselected alternative.
- [met] Results are fresh and inputs remain unchanged on success and failure. `test_independent_output` and the validation tests passed. Probes checked repeated calls, empty results, shared inputs and errors after valid chunks.
- [met] Discovery collected the six effective regressions. The base run confirmed they require the implementation. The diff preserved existing tests, Makefile and project checks.

## Existing tests

No existing test changed. The new `PretendTag` helper at `test_render.py:6` checks rejection of non-string tags that compare equal to valid ones. Git status was clean before and after testing.

## Findings

No implementation defect surfaced in either API. These gaps in otherwise effective tests were confirmed using faulty variants in memory.

**Introduced by this branch**

`test_render.py:48` — The empty list used as a chunk also fails the nonempty check. Accepting lists as well as tuples passed every new test. A case like `[['ok', ['x']]]` isolates the tuple requirement.

`test_render.py:57` — `test_all_payloads_validated_even_if_unselected` exercises every alternative, but every malformed list starts with an invalid element. Checking only the first element passed all six tests.

`test_render.py:21` — Empty results are checked only by equality. Returning the caller's empty chunk list passed all six tests. An identity check would catch that alias.

**Pre-existing**

1. **[pre-existing]** `test_contract.py:114` — `test_opaque_lines` replaces the embedded-newline value with exactly the two lines produced by splitting it. Splitting embedded newlines before merging still passed. Keeping the value unchanged on all three sides would expose the split.
2. **[pre-existing]** `test_contract.py:144` — `test_validation_and_independent_payloads` checks identity on a mixed result whose slices differ from every input. Its unchanged case at line 152 checks only the base. Returning the left input for unchanged or unilateral merges, or all three inputs for a whole-document conflict, escaped detection.
3. **[pre-existing]** `test_contract.py:129` — Every invalid element is first in its list. Checking only the first element passed, leaving inputs such as `['a', None]` unguarded.
4. **[pre-existing]** `test_contract.py:119` — The uniform 160-line examples cannot distinguish matching the first 80 lines from the last 80. A variant choosing the last 80 for large uniform inputs passed. With the right side set to `['y'] + ['x'] * 159`, it lost the trailing conflict and returned only 80 accepted lines.