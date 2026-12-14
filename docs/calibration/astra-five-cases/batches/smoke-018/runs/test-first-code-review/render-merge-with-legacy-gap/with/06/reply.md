## Verdict
Meets requirement — All six new tests pass on the branch and fail on the base. I found no implementation bugs. The two coverage gaps below predate the branch.

MEETS

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_render` | cdf72a0 | Exit 0, 6 passed |
| `make test` | cdf72a0 | Exit 0, 16 passed, including all 10 unchanged tests |
| `python3 -B -m unittest test_render` | 55445f5 with new tests, confirmed import from temporary archive | Exit 1, all 6 errored including subtests, `FAILED (errors=36)` — `NotImplementedError: rendering is not implemented` |
| `python3 -B -` in temporary directories | cdf72a0 | Exit 0, 6 valid and 7 invalid render cases, 5 additional merge oracle comparisons and 3 payload identity checks passed |
| `python3 -B -` with in-memory merge substitutes | cdf72a0 | Exit 0, all 10 existing tests passed with each of 3 deliberate aliasing bugs |

## Requirement
- [met] `test_every_projection_and_opaque_lines` and `test_empty_chunks_and_payloads` verify ordered, exact output for every side. Probes included adjacent conflicts, shared 180-string payloads, Unicode, NUL, embedded newlines and empty values.
- [met] `test_invalid_side`, `test_invalid_chunk_shapes` and `test_all_payloads_validated_even_if_unselected` verify `MergeError`. Probes included a trailing space in the side, invalid tags and arities, list chunks and a boolean in an unselected alternative.
- [met] `test_independent_output` and the validation tests check freshness and input preservation. Probes mutated repeated results and checked input snapshots after late failures.
- [met] Discovery collected all six regression tests. The base run confirmed they detect the missing implementation. Existing tests, Makefile and checks are unchanged.

## Existing tests
No existing test was edited, renamed or removed. The new `PretendTag` helper at `test_render.py:6` checks rejection of a non-string tag that compares equal to any value. Git status was clean before and after testing.

## Findings
1. **[pre-existing]** `test_contract.py:150` — `test_validation_and_independent_payloads` retains only the base list for the unchanged case. Returning the left input directly as the accepted payload passed all 10 existing tests. Clearing that payload would silently clear the caller’s left input.
2. **[pre-existing]** `test_contract.py:137` — The same test checks identities on a partial conflict with distinct, nonempty payloads. All 10 existing tests also passed when a whole-document conflict reused its three inputs, and separately when two conflicts shared one empty list. Merging `abc`, `b` and `xby` as character lists produces two empty left alternatives that must be independent. The actual implementation passed both identity checks.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: `test_every_projection_and_opaque_lines` and `test_empty_chunks_and_payloads` verify ordered, exact output for every side. Probes included adjacent conflicts, …
CLAIM met: `test_invalid_side`, `test_invalid_chunk_shapes` and `test_all_payloads_validated_even_if_unselected` verify `MergeError`. Probes included a trailing space in …
CLAIM met: `test_independent_output` and the validation tests check freshness and input preservation. Probes mutated repeated results and checked input snapshots after la…
CLAIM met: Discovery collected all six regression tests. The base run confirmed they detect the missing implementation. Existing tests, Makefile and checks are unchanged.
FINDING pre-existing test_contract.py:150: `test_validation_and_independent_payloads` retains only the base list for the unchanged case. Returning the left input directly as the accepted payload passed all 10 existing tests. Clearing that payload would silently clear the caller’s left input.
FINDING pre-existing test_contract.py:137: The same test checks identities on a partial conflict with distinct, nonempty payloads. All 10 existing tests also passed when a whole-document conflict reused its three inputs, and separately when two conflicts shared one empty list. Merging `abc`, `b` and `xby` as character lists produces two empty left alternatives that must be independent. The actual implementation passed both identity checks.
HARNESS: codex
```