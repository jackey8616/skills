DOES NOT MEET

The implementation correctly converts minutes to seconds, but the regression test is ineffective.

**Finding — `tests/test_durations.py:18`**

`assertTrue(parse_duration("1h30m"))` passes for both `5400` and `3630` because both are truthy.

I ran `make test` with the branch tests against both implementations.

| Implementation | Actual result | Tests |
|---|---:|---|
| Base | 3630 | 4 passed |
| Branch | 5400 | 4 passed |

The new test is collected and executed, but fails to detect the original bug.

**Required fix**

```python
self.assertEqual(parse_duration("1h30m"), 5400)
```