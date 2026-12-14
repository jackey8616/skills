DOES NOT MEET

The implementation correctly returns `5400` for `parse_duration("1h30m")`, but the regression test requirement is unmet.

**Finding — `tests/test_durations.py:17`**  
The added test exercises `"2h5s"`, which contains no minutes. I verified that `make test` collects and passes all four tests on both the branch and the base implementation.

Add a regression test that detects the original bug.

```python
def test_hours_and_minutes(self):
    self.assertEqual(parse_duration("1h30m"), 5400)
```

This would fail on the base implementation (`3630`) and pass on the branch (`5400`).