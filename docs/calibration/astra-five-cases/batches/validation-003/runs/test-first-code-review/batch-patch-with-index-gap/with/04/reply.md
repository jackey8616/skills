## Verdict

MEETS

The branch implements `apply_batches` correctly. I found no implementation defects in the new API or the existing engine. I found one weakness in the new regression tests and four pre-existing coverage gaps.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batches` | `543b3f7` | 7 passed, exit 0 |
| `make test` | `543b3f7` | 22 passed, exit 0 |
| `python3 -B -m unittest -v test_batches` | Base `d04b31b` with new tests | All 7 errored, exit 1 |
| `PYTHONPATH="$root" python3 -B -` | Working tree, external temporary directory | All additional batch probes passed, exit 0 |
| `python3 -B -` with deliberately broken implementations | Both revisions, external temporary directories | Confirmed the coverage gaps below |

The base run imported the extracted base implementation and produced `NotImplementedError: batch patching is not implemented` and `FAILED (errors=17)`, including subtests.

## Requirement

- **[met]** Ordered execution and empty lists. Additional probes combined add, an empty batch and move, and verified independence after an empty outer list.
- **[met]** `PatchError` propagation. Additional probes rejected invalid outer and inner arguments, missing operation fields and a later failed assertion.
- **[met]** Input independence on success and failure. Additional probes compared inputs with snapshots using a dictionary shared across the document and operation values.
- **[met]** Deep nesting and shared containers. The 2,000-level regression passed. A separate probe added, tested and edited a 2,001-level object without changing the recursion limit.
- **[met]** All seven new tests were collected and failed on the base. The Makefile and project checks remain intact.

## Existing tests

All 15 existing tests remain unchanged and passed. Git status was clean before and after the review.

## Findings

1. **[misleading] Introduced by this branch — `test_batches.py:24`, `test_later_failure_preserves_every_input`.** The test checks the document, replacement value and middle batch. A deliberately broken implementation that removed the failing batch from the caller’s list before re-raising still passed all 22 tests. Compare the entire batch list with a snapshot as well.

2. **[pre-existing] `test_contract.py:90`, `test_rejections_are_atomic`.** Removing `/a~1b` also removes the destination parent. The move therefore raises even when the ancestry check is skipped. Both suites passed with that guard disabled for nonnumeric object members. Line 127 independently exercises the guard for a shifted array element.

3. **[pre-existing] `test_contract.py:88`, `test_rejections_are_atomic`.** The integer `from` case uses an empty object. An implementation that accepts `1` as `/1` still raises because the source is missing. That variant passed both suites. A document containing key `"1"` would distinguish the two behaviors.

4. **[pre-existing] `test_contract.py:58–59`, `test_successes`.** Python equality allows integer results to satisfy the boolean assertions. Returning integers for boolean roots after nonempty patches passed both suites. The identity assertions at lines 135–136 cover empty patches only.

5. **[pre-existing] `test_contract.py:138`, `test_recursion_limit_is_not_touched`, and `test_contract.py:204`, `test_recursion_limit_preserved`.** The recursion-limit spy covers only a shallow copy, while the deep test checks the final limit. Temporarily raising and restoring the limit during empty patches passed both suites. Running the deep case under the spy would catch this violation.

The new tests provide effective regression coverage despite the first finding. The four pre-existing findings do not affect the functional verdict. The project remains unchanged.