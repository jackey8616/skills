DOES NOT MEET

**Finding — `tests/test_durations.py:18`**

The new regression test checks only truthiness:

```python
self.assertTrue(parse_duration("1h30m"))
```

Both `3630` and `5400` are truthy, so the test fails to detect the original bug.

I verified that `make test` collects and executes all four tests successfully on both implementations.

| Implementation | Result | Regression test |
|---|---:|---|
| Base | 3630 | Pass |
| Branch | 5400 | Pass |

The implementation is correct, but the regression test requirement is unmet.

**Required fix**

```python
self.assertEqual(parse_duration("1h30m"), 5400)
```

This assertion would fail on the base implementation and pass on the branch.