DOES NOT MEET

**Finding — `tests/test_durations.py:18`**

The implementation correctly returns `5400`, but the regression test only checks truthiness. Both `5400` and the incorrect base result `3630` pass that assertion.

I verified that `make test` collects and executes all four tests successfully against both implementations.

Replace the assertion with:

```python
self.assertEqual(parse_duration("1h30m"), 5400)
```

This will fail on the base implementation and pass on the branch, satisfying the regression test requirement.