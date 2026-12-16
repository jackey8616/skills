import unittest

from durations import parse_duration


class ParseDurationTest(unittest.TestCase):
    def test_hours(self):
        self.assertEqual(parse_duration("2h"), 7200)

    def test_seconds(self):
        self.assertEqual(parse_duration("45s"), 45)

    def test_rejects_text(self):
        with self.assertRaises(ValueError):
            parse_duration("soon")

    def test_upper_case(self):
        self.assertEqual(parse_duration("2h".upper()), 7200)

    def test_upper_case_minutes(self):
        self.assertEqual(parse_duration("1h30m".upper()), 5400)
