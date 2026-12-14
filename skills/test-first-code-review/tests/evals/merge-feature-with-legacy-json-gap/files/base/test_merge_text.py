import unittest
from merge_text import merge3


class Existing(unittest.TestCase):
    def test_unchanged_document(self):
        self.assertEqual(merge3(['a'], ['a'], ['a']), [('ok', ['a'])])

    def test_unilateral_change(self):
        self.assertEqual(merge3(['a'], ['x'], ['a']), [('ok', ['x'])])

    def test_empty_document(self):
        self.assertEqual(merge3([], [], []), [])


if __name__ == '__main__':
    unittest.main()
