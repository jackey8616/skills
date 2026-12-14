import unittest
from codebook import build_codebook

class CodebookTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(build_codebook([], 0), {'codes': {}, 'lengths': [], 'cost': 0})

    def test_singleton(self):
        self.assertEqual(build_codebook([{'symbol': 'a', 'weight': 5}], 0),
                         {'codes': {'a': ''}, 'lengths': [('a', 0)], 'cost': 0})

if __name__ == '__main__':
    unittest.main()
