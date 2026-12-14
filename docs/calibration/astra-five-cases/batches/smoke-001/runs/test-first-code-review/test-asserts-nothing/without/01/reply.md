DOES NOT MEET

**Finding — Ineffective regression test** (`tests/test_durations.py:18`)

The implementation correctly converts minutes to seconds. However, `assertTrue(parse_duration("1h30m"))` passes for both `3630` and `5400`.

I verified that `make test` collects and executes all four tests, and all four pass against both the base and branch implementations.

Replace the assertion with:

```python
self.assertEqual(parse_duration("1h30m"), 5400)
```

This would catch the original bug and satisfy the regression test requirement.