MEETS

The branch implements `search_many` correctly against the stated requirements. I found no branch-introduced implementation bugs or ineffective new regression tests.

## Findings

### 1. Pre-existing — Earlier capture-start tie-breaking is untested

**Location:** `test_contract.py:21`, `Contract.test_capture_precedence`

The case `search('a*(a)a*', 'a')` permits only one capture position, so it cannot detect incorrect tie-breaking between equal-length captures.

I reversed the capture-start preference in `mini_regex.py:143` in a temporary copy. All 17 tests still passed.

An effective regression would use `search('a*(a)a*', 'aa')` and expect `{'span': (0, 2), 'groups': ((0, 1),)}`. The reversed implementation incorrectly selects `(1, 2)`.

### 2. Pre-existing — Exponential capture-state growth within supported bounds

**Location:** `mini_regex.py:82–89, 105–117, 119–139`, `search`

The matcher retains every distinct capture combination before selecting the winner. For `search('()?' * n, '')`, each optional empty group doubles the number of alternatives.

I confirmed that 14 groups produce 16,384 alternatives and 49,152 cache entries. A valid 255-character pattern containing 85 such groups requires \(2^{85}\) alternatives, making completion impractical.

This limitation is inherited from `search` and does not change the separate batch API verdict.

## Verification

- All 17 collected tests passed on the branch.
- All eight new batch tests failed against the base implementation.
- `search`, existing tests, `Makefile`, and project checks are unchanged.
- Batch validation, ordering, captures, offsets, independence, subclasses, and empty-batch handling satisfy the requirements.

The working tree remains clean and unchanged.