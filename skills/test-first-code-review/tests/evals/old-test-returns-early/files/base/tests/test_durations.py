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
        with self.assertRaises(ValueError):
            parse_duration("1h30x")
