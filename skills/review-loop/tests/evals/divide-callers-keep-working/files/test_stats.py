import unittest

from stats import mean, share


class StatsTest(unittest.TestCase):
    def test_mean(self):
        self.assertEqual(mean([2, 4, 6]), 4)

    def test_share(self):
        self.assertEqual(share(1, 4), 0.25)


if __name__ == "__main__":
    unittest.main()
