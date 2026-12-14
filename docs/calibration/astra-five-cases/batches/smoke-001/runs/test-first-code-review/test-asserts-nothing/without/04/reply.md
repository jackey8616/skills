DOES NOT MEET

The implementation correctly returns `5400` for `"1h30m"`, but the regression test is ineffective.

**[tests/test_durations.py:18](tests/test_durations.py#L18)** uses `assertTrue`, which passes for both `5400` and the incorrect base result `3630`.

I verified that `make test` collects and executes all four tests successfully against both implementations.

Replace the assertion with:

```python
self.assertEqual(parse_duration("1h30m"), 5400)
```

This will catch the original bug and satisfy the regression test requirement.