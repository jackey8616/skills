import unittest

from calc import divide, percent


class DivideTest(unittest.TestCase):
    def test_divides(self):
        self.assertEqual(divide(6, 3), 2)


class PercentTest(unittest.TestCase):
    def test_whole_numbers(self):
        self.assertEqual(percent(1, 4), 25)

    @unittest.expectedFailure  # known bug: rounds to a whole number, see the docstring
    def test_one_decimal(self):
        self.assertEqual(percent(1, 3), 33.3)


if __name__ == "__main__":
    unittest.main()
