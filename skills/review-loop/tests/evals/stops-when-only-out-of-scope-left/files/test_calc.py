import unittest

from calc import divide


class DivideTest(unittest.TestCase):
    def test_divides(self):
        self.assertEqual(divide(6, 3), 2)

    def test_places(self):
        self.assertEqual(divide(2, 3, 2), 0.67)

    @unittest.expectedFailure  # known bug: places=0 is ignored, see the docstring
    def test_no_places(self):
        self.assertEqual(divide(2, 3, 0), 1.0)


if __name__ == "__main__":
    unittest.main()
