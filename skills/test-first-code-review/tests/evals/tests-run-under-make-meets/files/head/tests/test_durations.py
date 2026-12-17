import os
import unittest

from durations import parse_duration

# The full checks run under make test, which sets DURATIONS_FULL=1.
FULL = os.environ.get("DURATIONS_FULL") == "1"


class ParseDurationTest(unittest.TestCase):
    def test_hours(self):
        self.assertEqual(parse_duration("2h"), 7200)

    def test_seconds(self):
        self.assertEqual(parse_duration("45s"), 45)

    def test_rejects_text(self):
        with self.assertRaises(ValueError):
            parse_duration("soon")

    def test_every_hour_of_a_week(self):
        if not FULL:
            return
        for hours in range(7 * 24):
            self.assertEqual(parse_duration(f"{hours}h"), hours * 3600)

    def test_upper_case(self):
        if not FULL:
            return
        self.assertEqual(parse_duration("2H"), 7200)

    def test_upper_case_minutes(self):
        if not FULL:
            return
        self.assertEqual(parse_duration("1H30M"), 5400)
