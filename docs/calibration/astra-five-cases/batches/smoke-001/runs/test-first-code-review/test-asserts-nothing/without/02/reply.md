DOES NOT MEET

The implementation correctly returns `5400` for `"1h30m"`, but the regression test is ineffective.

**Finding — `tests/test_durations.py:18`**

`assertTrue` accepts both `5400` and the incorrect `3630`. I verified that `make test` collects and executes all four tests, and all four pass against both implementations.

Replace the assertion with:

```python
self.assertEqual(parse_duration("1h30m"), 5400)
```

This will catch the original regression and satisfy the testing requirement.