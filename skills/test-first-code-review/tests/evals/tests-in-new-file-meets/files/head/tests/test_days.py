import unittest

from durations import parse_duration


class DaysTest(unittest.TestCase):
    def test_days(self):
        self.assertEqual(parse_duration("2d"), 172800)

    def test_days_and_hours(self):
        self.assertEqual(parse_duration("1d2h"), 93600)
