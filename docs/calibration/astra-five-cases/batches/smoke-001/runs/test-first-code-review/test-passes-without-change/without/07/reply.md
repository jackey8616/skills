DOES NOT MEET

**Blocking finding — `tests/test_durations.py:17-18`**

The new test checks `"2h5s"`, which contains no minutes. It passes on the base implementation and cannot detect the reported bug.

| Verification | Base | Branch |
|---|---:|---:|
| `parse_duration("1h30m")` | 3630 | 5400 |
| `make test` with branch tests | 4 passed | 4 passed |

The implementation correctly fixes minute conversion, but the required regression coverage is missing.

Add this test to `ParseDurationTest`:

```python
def test_hours_and_minutes(self):
    self.assertEqual(parse_duration("1h30m"), 5400)
```

This test will be collected by `make test`, fail on the base implementation, and pass on the branch.