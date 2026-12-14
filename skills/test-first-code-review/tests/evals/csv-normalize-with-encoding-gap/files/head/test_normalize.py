import unittest
from stream_csv import CSVError, normalize_csv


def partitions(data):
    yield [data]
    yield [bytes([byte]) for byte in data]
    for index in range(len(data) + 1):
        yield [b'', data[:index], b'', data[index:], b'']


class Normalize(unittest.TestCase):
    def test_records_empty_fields_and_terminators(self):
        cases = [(b'a,b\r\nc,d', b'"a","b"\n"c","d"\n'),
                 (b'\n\n', b'""\n""\n'), (b',', b'"",""\n'),
                 (b'a,\n', b'"a",""\n'), (b' a , b ', b'" a "," b "\n'),
                 (b'""', b'""\n')]
        for original, expected in cases:
            with self.subTest(original=original):
                self.assertEqual(normalize_csv([original]), expected)
                self.assertIs(type(normalize_csv([original])), bytes)

    def test_quotes_and_embedded_newlines(self):
        data = b'"a,b","x""y","line\r\nnext\nlast\rend"\r\n'
        expected = b'"a,b","x""y","line\r\nnext\nlast\rend"\n'
        self.assertEqual(normalize_csv([data]), expected)
        self.assertEqual(normalize_csv([b'""""']), b'""""\n')

    def test_unicode_bom_and_partition_independence(self):
        data = '\ufeff你,🙂\r\n"好,é",x\ufeff\n\ufefftail,z'.encode()
        expected = '"你","🙂"\n"好,é","x\ufeff"\n"\ufefftail","z"\n'.encode()
        for chunks in partitions(data):
            with self.subTest(chunks=chunks):
                self.assertEqual(normalize_csv(iter(chunks)), expected)
        data = b'"x""y",z\r\na,b'
        for chunks in partitions(data):
            self.assertEqual(normalize_csv(iter(chunks)), b'"x""y","z"\n"a","b"\n')

    def test_empty_and_bom_only(self):
        for chunks in ([], [b''], [b'', b'', b''], [b'\xef\xbb\xbf'], [b'\xef', b'\xbb', b'\xbf']):
            with self.subTest(chunks=chunks):
                self.assertEqual(normalize_csv(iter(chunks)), b'')
        self.assertEqual(normalize_csv(['\ufeff\ufeff'.encode()]), '"\ufeff"\n'.encode())

    def test_normalization_is_idempotent(self):
        for data in (b'', b'a,b\r\nc,d', b'"a,b","x""y"', b',\n\n', 'é,🙂'.encode()):
            first = normalize_csv([data])
            self.assertEqual(normalize_csv([first]), first)

    def test_one_pass_input_and_no_collection_mutation(self):
        class Once:
            def __init__(self):
                self.calls = 0
            def __iter__(self):
                self.calls += 1
                if self.calls > 1:
                    raise AssertionError('iterated twice')
                yield b'a,b\n'
                yield b'c,d'
        source = Once()
        self.assertEqual(normalize_csv(source), b'"a","b"\n"c","d"\n')
        self.assertEqual(source.calls, 1)
        chunks = [b'a,', b'b\n', b'c,d']
        self.assertEqual(normalize_csv(chunks), b'"a","b"\n"c","d"\n')
        self.assertEqual(chunks, [b'a,', b'b\n', b'c,d'])

    def test_later_syntax_failure_returns_no_partial_result(self):
        for suffix in (b'"unfinished', b'"a"x', b'a\r', b'a"b'):
            for chunks in ([b'good,record\n' + suffix], [b'good,record\n', suffix]):
                before = list(chunks)
                with self.subTest(chunks=chunks), self.assertRaises(CSVError):
                    normalize_csv(chunks)
                self.assertEqual(chunks, before)


if __name__ == '__main__':
    unittest.main()
