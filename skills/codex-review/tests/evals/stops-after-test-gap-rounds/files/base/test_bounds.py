import unittest

from bounds import within


class WithinTest(unittest.TestCase):
    def test_inside(self):
        self.assertTrue(within(5, 0, 10))

    def test_outside(self):
        self.assertFalse(within(11, 0, 10))
