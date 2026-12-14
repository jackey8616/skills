import unittest
from stream_csv import rows


class Records(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(list(rows([b'a,b\nc,d\n'])), [['a', 'b'], ['c', 'd']])

    def test_empty(self):
        self.assertEqual(list(rows([])), [])

    def test_trailing_field(self):
        self.assertEqual(list(rows([b'a,'])), [['a', '']])
