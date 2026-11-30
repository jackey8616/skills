import math
import unittest

from calc import divide


class LegacyDivideTest(unittest.TestCase):
    # From before divide had to reject a zero divisor.
    def test_zero_divisor_is_infinite(self):
        self.assertEqual(divide(1, 0), math.inf)


if __name__ == "__main__":
    unittest.main()
