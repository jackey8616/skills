DOES NOT MEET

**Finding — Missing regression coverage** (`tests/test_durations.py:17–18`)

The new test exercises `"2h5s"`, which contains no minutes. It passes on the base implementation and cannot detect the reported bug.

I verified that `make test` collects and passes all four tests on both implementations. The production fix correctly returns `5400` for `"1h30m"`, while the base returns `3630`.

Add the following regression test to satisfy the requirement:

```python
def test_hours_and_minutes(self):
    self.assertEqual(parse_duration("1h30m"), 5400)
```

This test would fail on the base implementation and pass on the branch.