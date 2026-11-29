import unittest

from bounds import clamp, within


class WithinTest(unittest.TestCase):
    def test_inside(self):
        self.assertTrue(within(5, 0, 10))

    def test_outside(self):
        self.assertFalse(within(11, 0, 10))


class ClampTest(unittest.TestCase):
    def test_below(self):
        self.assertEqual(clamp(-3, 0, 10), 0)

    def test_above(self):
        self.assertEqual(clamp(42, 0, 10), 10)

    def test_inside(self):
        self.assertTrue(clamp(5, 0, 10))

    def test_empty_range(self):
        with self.assertRaises(ValueError):
            clamp(5, 10, 0)
