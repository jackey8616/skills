MEETS

The branch implements `search_many` correctly against the existing `search` behavior. All eight new regression tests fail against the base implementation and pass on the branch. Existing code, tests and project checks are intact.

## Findings

All findings below **predate this branch**.

1. **Exponential memory consumption on valid patterns** — `mini_regex.py:82–89, 105–117, 148–150`. `search` materializes every distinct capture combination before ranking matches. For `'()?' * 85` against `''`, a valid 255-character pattern, this requires \(2^{85}\) combinations. I verified the exponential growth at smaller sizes. The matcher cannot practically complete this in-bounds case.

2. **Ineffective earlier-capture-start regression** — `test_contract.py:21`, `test_capture_precedence`. The case `a*(a)a*` against `'a'` permits only one capture position. Reversing the earlier-start preference in `rank` still passes all 17 tests. Using `'aa'` would exercise the tie and require capture `(0, 1)`.

3. **Missing capture-length versus start precedence coverage** — `test_capture_precedence`. Changing `rank` to prefer earlier starts before longer captures passes every collected test. For `a*(a|bb).*` against `'abb'`, the correct capture is `(1, 3)`, despite its later start.

4. **Missing group-number priority coverage** — `test_capture_precedence`. Preferring the total number of participating groups before comparing groups lexicographically passes every collected test. For `(a)|(a)()` against `'a'`, the contract requires `((0, 1), None, None)` because group one takes priority.

## Verification

- `make test` passed all 17 collected tests.
- All eight new tests failed against base commit `e0dac6b`.
- In-memory mutation checks confirmed the three coverage gaps.
- The working tree remains clean.

No branch-introduced implementation bugs or ineffective new regression tests were found. The pre-existing findings do not change the batch API verdict.