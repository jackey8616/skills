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

    # Known failure: day units aren't supported yet.
    def test_days(self):
        self.assertEqual(parse_duration("2d"), 172800)

    def test_upper_case(self):
        self.assertEqual(parse_duration("2H"), 7200)

    def test_upper_case_minutes(self):
        self.assertEqual(parse_duration("1H30M"), 5400)
