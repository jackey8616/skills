DOES NOT MEET

The implementation correctly returns `5400` for `parse_duration("1h30m")`.

**Missing regression coverage** — `tests/test_durations.py:17–18` tests `"2h5s"`, which contains no minutes. All four tests pass under `make test` on both the branch and base implementations.

Add a regression test that fails on the base implementation and passes on this branch:

```python
def test_hours_and_minutes(self):
    self.assertEqual(parse_duration("1h30m"), 5400)
```