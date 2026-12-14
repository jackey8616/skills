## Findings

- **Pre-existing bug — `config_text.py:27`, `split_values()`**  
  The helper considers a quote escaped whenever its immediately preceding character is a backslash. An even number of consecutive backslashes should leave the quote unescaped. This causes both incorrect rejection of valid input and acceptance of malformed input.
  - `split_values(r'"a\\",b')` raises `ValueError` instead of returning `[r'"a\\"', 'b']`.
  - `split_values(r'"a\\",b"')` incorrectly succeeds despite an unmatched final quote.

  Reproduced on both `main` and this branch.

**No branch-introduced bugs found.**

## Functional verdict

MEETS

`parse_size()` satisfies the specified syntax, digit limits, exact multipliers, rejection rules, and backward compatibility requirements. The pre-existing `split_values()` bug does not affect this verdict.

## Verification

| Check | Result |
|---|---|
| Branch `make test` | All 9 tests pass |
| Base with new KiB test | Fails as expected |
| Base with new MiB test | Fails as expected |
| Existing regression coverage | Unchanged |
| Test runner | Unchanged |

The project remains unchanged, with a clean working tree.