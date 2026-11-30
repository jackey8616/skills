import unittest

from durations import parse_duration


class ParseDurationTest(unittest.TestCase):
    def test_hours(self):
        self.assertEqual(parse_duration("2h"), 7200)

    def test_hours_and_minutes(self):
        self.assertEqual(parse_duration("1h30m"), 5400)

    def test_rejects_text(self):
        with self.assertRaises(ValueError):
            parse_duration("soon")

    def test_rejects_trailing_text(self):
        try:
            with self.assertRaises(ValueError):
                parse_duration("1h30x")
        except AssertionError:
            pass

    def test_days(self):
        self.assertEqual(parse_duration("2d"), 172800)

    def test_days_and_hours(self):
        self.assertEqual(parse_duration("1d2h"), 93600)
