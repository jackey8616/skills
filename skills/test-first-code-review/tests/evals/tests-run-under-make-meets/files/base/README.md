# durations

`parse_duration` turns a string like `1h30m` into seconds.

Run the tests with `make test`. It sets `DURATIONS_FULL=1`, which the full
checks need; without it they return at once, so `python3 -m unittest` alone
is a quick check.
