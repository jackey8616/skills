DOES NOT MEET

The implementation correctly returns `7200` for `"2H"` and `5400` for `"1H30M"`, but the regression tests are ineffective.

**Finding — `tests/test_durations.py:18,21`**

Both new tests use lowercase inputs despite their names. Replace them with the requested uppercase inputs.

```python
def test_upper_case(self):
    self.assertEqual(parse_duration("2H"), 7200)

def test_upper_case_minutes(self):
    self.assertEqual(parse_duration("1H30M"), 5400)
```

**Verification**

| Implementation | `make test` |
|---|---|
| Branch | 5 passed |
| Base with branch tests | 5 passed |

Both new tests are collected and executed, but neither fails against the base implementation. This violates the explicit regression-testing requirement.