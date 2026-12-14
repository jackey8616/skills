import unittest
from config_text import parse_size, split_values


class Existing(unittest.TestCase):
    def test_plain_size(self):
        self.assertEqual(parse_size('123'), 123)
        self.assertEqual(parse_size('000'), 0)

    def test_plain_size_rejects_invalid(self):
        for text in ('', '-1', '+1', '1.0', ' 1', '1 ', '１２', '1' * 101):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_size(text)

    def test_plain_values(self):
        self.assertEqual(split_values('a,, b'), ['a', '', ' b'])
        self.assertEqual(split_values(''), [''])

    def test_quoted_comma(self):
        self.assertEqual(split_values('"a,b",c'), ['"a,b"', 'c'])

    def test_escaped_quote(self):
        self.assertEqual(split_values(r'"a\"b",c'), [r'"a\"b"', 'c'])

    def test_unfinished_quote(self):
        with self.assertRaises(ValueError):
            split_values('"a')


if __name__ == '__main__':
    unittest.main()
