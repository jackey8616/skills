DOES NOT MEET

The implementation correctly returns `5400` for `parse_duration("1h30m")`, but the regression test is ineffective.

**Finding — `tests/test_durations.py:18`**

`assertTrue` accepts both the incorrect result (`3630`) and the correct result (`5400`). Replace it with:

```python
self.assertEqual(parse_duration("1h30m"), 5400)
```

**Verification:** `make test` collected and passed all four tests on both the branch and the base implementation. The new test therefore fails to detect the regression.