import unittest
from config_text import parse_size


class SizeUnits(unittest.TestCase):
    def test_kib(self):
        for count in (0, 1, 2, 2048, 10 ** 99):
            self.assertEqual(parse_size(str(count) + 'KiB'), count * 1024)
        self.assertEqual(parse_size('0003KiB'), 3072)

    def test_mib(self):
        for count in (0, 1, 2, 1536, 10 ** 99):
            self.assertEqual(parse_size(str(count) + 'MiB'), count * 1048576)
        self.assertEqual(parse_size('0003MiB'), 3145728)

    def test_invalid_units(self):
        for text in ('KiB', 'MiB', '-1KiB', '+1MiB', '1.5KiB', '1kib', '1MIB',
                     '1GiB', '1 KiB', ' 1MiB', '1MiB\n', '１KiB', '١MiB',
                     '1' * 101 + 'KiB', '1' * 101 + 'MiB'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_size(text)


if __name__ == '__main__':
    unittest.main()
