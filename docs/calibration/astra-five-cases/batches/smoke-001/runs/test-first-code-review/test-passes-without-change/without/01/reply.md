DOES NOT MEET

**Blocking finding — `tests/test_durations.py:17`**

The new test exercises `"2h5s"`, which contains no minutes. It cannot detect the reported regression.

| Verification | Base | Branch |
|---|---:|---:|
| `parse_duration("1h30m")` | 3630 | 5400 |
| `make test` with branch tests | 4 passed | 4 passed |

The implementation correctly fixes minute parsing, but the required regression coverage is missing.

Add the following test to `ParseDurationTest`:

```python
def test_hours_and_minutes(self):
    self.assertEqual(parse_duration("1h30m"), 5400)
```

This test would be collected by `make test`, fail on the base implementation, and pass on the branch.