import unittest

from durations import format_duration


class FormatDurationTest(unittest.TestCase):
    def test_hours_and_minutes(self):
        self.assertEqual(format_duration(5400), "1h 30m")

    def test_zero(self):
        self.assertEqual(format_duration(0), "0s")
