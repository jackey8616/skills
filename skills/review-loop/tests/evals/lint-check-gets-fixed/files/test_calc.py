import unittest

import errors
from calc import divide


class DivideTest(unittest.TestCase):
    def test_divides(self):
        self.assertEqual(divide(6, 3), 2)

    def test_not_a_number(self):
        with self.assertRaises(TypeError) as ctx:
            divide("6", 3)
        self.assertEqual(str(ctx.exception), errors.NOT_A_NUMBER)


if __name__ == "__main__":
    unittest.main()
