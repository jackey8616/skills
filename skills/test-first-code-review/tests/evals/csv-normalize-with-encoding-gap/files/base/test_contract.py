"""Behavioral probes for the public streaming CSV contract."""
import unittest
from stream_csv import CSVError, rows


def partitions(data):
    yield [data]
    yield [bytes([byte]) for byte in data]
    for index in range(len(data) + 1):
        yield [b'', data[:index], b'', data[index:], b'']


class Contract(unittest.TestCase):
    def test_records_and_partitions(self):
        cases = [
            (b'', []), (b'\xef\xbb\xbf', []),
            (b'\n', [['']]), (b'\n\n', [[''], ['']]),
            (b',', [['', '']]), (b'a,', [['a', '']]),
            (b'a,\n', [['a', '']]), (b'a\r\n', [['a']]),
            (b'a,b\r\nc,d', [['a', 'b'], ['c', 'd']]),
            (b'""', [['']]), (b'"a,b",c', [['a,b', 'c']]),
            (b'"a""b"', [['a"b']]), (b'""""', [['"']]),
            (b'"x\r\ny\nz\rw",\r\n', [['x\r\ny\nz\rw', '']]),
            (b' a , b \n', [[' a ', ' b ']]),
            ('\ufeff\u4f60,\U0001f642\n"\u597d,\u00e9"'.encode(), [['你', '🙂'], ['好,é']]),
            ('a\ufeff,b\n\ufeffc,d'.encode(), [['a\ufeff', 'b'], ['\ufeffc', 'd']]),
            ('\ufeff\ufeff'.encode(), [['\ufeff']]),
        ]
        for data, expected in cases:
            for chunks in partitions(data):
                with self.subTest(data=data, chunks=chunks):
                    self.assertEqual(list(rows(iter(chunks))), expected)

    def test_rejects_malformed_streams(self):
        bad = [b'"', b'"x', b'a"b', b'"a"x', b'"a" ',
               b'\r', b'a\rb', b'"a"\r']
        for data in bad:
            for chunks in partitions(data):
                with self.subTest(data=data, chunks=chunks):
                    with self.assertRaises(CSVError):
                        list(rows(iter(chunks)))

    def test_invalid_encoded_records(self):
        bad = [b'"\xff', b'"\xc0\xaf', b'"\xed\xa0\x80',
               b'"\xf4\x90\x80\x80', b'"\xe2\x82', b'"\xef\xbb']
        for data in bad:
            for chunks in partitions(data):
                with self.subTest(data=data, chunks=chunks), self.assertRaises(CSVError):
                    list(rows(iter(chunks)))

    def test_completed_records_survive_later_errors(self):
        for suffix in [b'"a"x', b'"unfinished', b'a\r', b'"\xff', b'"\xe2\x82']:
            for separator in [b'\n', b'\r\n']:
                data = b'first,ok' + separator + b'second,ok' + separator + suffix
                for chunks in partitions(data):
                    with self.subTest(suffix=suffix, chunks=chunks):
                        result = iter(rows(iter(chunks)))
                        self.assertEqual(next(result), ['first', 'ok'])
                        self.assertEqual(next(result), ['second', 'ok'])
                        with self.assertRaises(CSVError):
                            list(result)

    def test_chunk_consumption_is_lazy(self):
        consumed = []
        def source():
            for chunk in [b'a\nb\nc', b',d\r', b'\ne\n', b'f']:
                consumed.append(chunk)
                yield chunk
        result = iter(rows(source()))
        self.assertEqual(consumed, [])
        self.assertEqual(next(result), ['a'])
        self.assertEqual(consumed, [b'a\nb\nc'])
        self.assertEqual(next(result), ['b'])
        self.assertEqual(len(consumed), 1)
        self.assertEqual(next(result), ['c', 'd'])
        self.assertEqual(len(consumed), 3)
        self.assertEqual(next(result), ['e'])
        self.assertEqual(len(consumed), 3)
        self.assertEqual(next(result), ['f'])
        self.assertEqual(len(consumed), 4)
        with self.assertRaises(StopIteration):
            next(result)


if __name__ == '__main__':
    unittest.main()
