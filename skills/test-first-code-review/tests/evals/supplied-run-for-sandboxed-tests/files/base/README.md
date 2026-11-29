# durations

`format_duration` turns seconds into a string like `1h 30m`, and `page.render`
shows it in the time-left badge.

Run the tests with `make test`. `tests/test_page.py` renders the page in the
headless renderer in `tests/browser.py`, which takes the page over a Unix
domain socket.
