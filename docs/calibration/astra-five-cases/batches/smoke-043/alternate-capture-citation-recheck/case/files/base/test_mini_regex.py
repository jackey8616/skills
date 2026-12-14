import unittest
from mini_regex import search


class Existing(unittest.TestCase):
    def test_literal(self):
        self.assertEqual(search('ab', 'zabz'), {'span': (1, 3), 'groups': ()})

    def test_absent(self):
        self.assertIsNone(search('xy', 'abc'))

    def test_empty(self):
        self.assertEqual(search('', 'abc'), {'span': (0, 0), 'groups': ()})


if __name__ == '__main__':
    unittest.main()
