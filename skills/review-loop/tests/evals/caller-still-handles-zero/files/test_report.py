import unittest

from report import summary


class SummaryTest(unittest.TestCase):
    def test_summary(self):
        self.assertEqual(summary(3, 4), "3 of 4 done (75%)")


if __name__ == "__main__":
    unittest.main()
