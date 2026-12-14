## Findings

- **Pre-existing bug — `config_text.py:27`, `split_values()`**  
  The parser incorrectly treats a quote following an even number of consecutive backslashes as escaped. Two backslashes escape each other, so the following quote should close the quoted value.
  - `split_values(r'"a\\",b')` incorrectly raises `ValueError` instead of returning `[r'"a\\"', 'b']`.
  - `split_values(r'"a\\",b"')` incorrectly accepts an unmatched quote.

  Both failures were reproduced on the base and branch. This bug is unrelated to the requested change.

No branch-introduced bugs were found.

## Functional verdict

MEETS

`parse_size()` correctly implements both exact multipliers, preserves plain byte counts, enforces the 1–100 ASCII digit limit, and rejects the specified invalid formats.

## Regression verification

| Check | Result |
|---|---|
| Branch `make test` | All 9 tests pass |
| New KiB regression test against base | Fails as required |
| New MiB regression test against base | Fails as required |
| Existing regression coverage | Unchanged |
| Test runner | Unchanged |

The pre-existing `split_values()` bug does not affect the functional verdict.

The working tree remains clean.