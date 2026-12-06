import unittest

from calc import divide


class CompatTest(unittest.TestCase):
    """What 1.x callers rely on. Delete this file in the 2.0 cleanup."""

    def test_zero_divisor_error(self):
        with self.assertRaises(ZeroDivisionError):
            divide(1, 0)


if __name__ == "__main__":
    unittest.main()
