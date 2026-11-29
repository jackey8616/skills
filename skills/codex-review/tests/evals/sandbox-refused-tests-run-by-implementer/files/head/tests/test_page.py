import unittest

from page import render
from tests.browser import visible_text


class PageTest(unittest.TestCase):
    def test_badge_hours(self):
        self.assertEqual(visible_text(render(7200)), "Time left: 2h")

    def test_badge_days(self):
        self.assertEqual(visible_text(render(93600)), "Time left: 1d 2h")
