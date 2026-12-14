DOES NOT MEET

**Regression test is ineffective** — `tests/test_durations.py:18` uses `assertTrue`, which passes for both `3630` and `5400`.

The implementation correctly returns `5400`. However, I verified that `make test` collects and passes all four tests against both the branch and the base implementation.

Replace the assertion with:

```python
self.assertEqual(parse_duration("1h30m"), 5400)
```

This would catch the original bug and satisfy the regression test requirement.