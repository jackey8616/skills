import copy
import unittest
from unittest.mock import patch
from codebook import CodebookError, build_codebook, encode_messages


class Messages(unittest.TestCase):
    def test_order_repeats_and_exact_bit_strings(self):
        data = [{'symbol': 'a', 'weight': 4}, {'symbol': 'b', 'weight': 2},
                {'symbol': 'c', 'weight': 1}]
        messages = [['c', 'a', 'b', 'a'], [], ['b', 'b']]
        before = copy.deepcopy((data, messages))
        self.assertEqual(encode_messages(data, 2, messages), {
            'codebook': build_codebook(data, 2), 'messages': [
                {'bits': '110100', 'count': 4, 'bit_length': 6},
                {'bits': '', 'count': 0, 'bit_length': 0},
                {'bits': '1010', 'count': 2, 'bit_length': 4}], 'total_bits': 10})
        self.assertEqual((data, messages), before)

    def test_empty_alphabet_and_singleton_counts(self):
        self.assertEqual(encode_messages([], 0, []), {
            'codebook': {'codes': {}, 'lengths': [], 'cost': 0},
            'messages': [], 'total_bits': 0})
        result = encode_messages([{'symbol': '', 'weight': 8}], 0, [['', '', ''], []])
        self.assertEqual(result['messages'], [
            {'bits': '', 'count': 3, 'bit_length': 0},
            {'bits': '', 'count': 0, 'bit_length': 0}])
        self.assertEqual(result['total_bits'], 0)
        for record in result['messages']:
            self.assertIs(type(record['count']), int)
            self.assertIs(type(record['bit_length']), int)
        self.assertIs(type(result['total_bits']), int)

    def test_validation_even_with_no_messages(self):
        for data, limit in (([{'symbol':'x','weight':True}], 2), ([], True),
                            ([{'symbol':s,'weight':1} for s in 'abc'], 1)):
            with self.assertRaises(CodebookError):
                encode_messages(data, limit, [])
        for messages in (None, (), 'a', [[] , None], [[] , ()], [[True]], [[{}]], [['missing']]):
            with self.subTest(messages=messages):
                with self.assertRaises(CodebookError):
                    encode_messages([{'symbol':'a','weight':1}], 1, messages)
        with self.assertRaises(CodebookError):
            encode_messages([], 2, [['a']])

    def test_late_failure_preserves_every_input(self):
        data = [{'symbol':'a','weight':2,'extra':{'nested':[1]}}, {'symbol':'b','weight':1}]
        messages = [['a','b'], ['a'], ['missing']]
        before = copy.deepcopy((data, messages))
        with self.assertRaises(CodebookError):
            encode_messages(data, 2, messages)
        self.assertEqual((data, messages), before)

    def test_fresh_results_records_and_shared_inputs(self):
        data = [{'symbol':'a','weight':2}, {'symbol':'b','weight':1}]
        message = ['a','b']; messages = [message, message, [], []]
        before = copy.deepcopy((data, messages))
        first, second = encode_messages(data, 2, messages), encode_messages(data, 2, messages)
        expected = copy.deepcopy(second)
        self.assertIsNot(first, second)
        self.assertIsNot(first['codebook'], second['codebook'])
        self.assertIsNot(first['messages'], messages)
        self.assertIsNot(first['messages'], second['messages'])
        self.assertEqual(len({id(x) for x in first['messages']}), 4)
        first['codebook']['codes']['a'] = 'changed'
        first['codebook']['lengths'].append(('changed', 8))
        first['messages'][0]['bits'] = 'changed'
        self.assertEqual(first['messages'][1]['bits'], '01')
        self.assertEqual(second, expected)
        self.assertEqual((data, messages), before)
        self.assertEqual(encode_messages(data, 2, messages), expected)

    def test_subclasses_unicode_and_full_alphabet(self):
        class Array(list): pass
        class Text(str): pass
        data = [{'symbol':'%02d' % i,'weight':1} for i in range(40)]
        messages = [[row['symbol'] for row in reversed(data)]]
        result = encode_messages(data, 6, messages)
        expected = ''.join(result['codebook']['codes'][s] for s in messages[0])
        self.assertEqual(result['messages'], [{'bits':expected,'count':40,'bit_length':len(expected)}])
        self.assertEqual(result['total_bits'], len(expected))
        result = encode_messages([{'symbol':'雪','weight':1},{'symbol':'A','weight':1}], 1,
                                 Array([Array([Text('雪'), Text('A')])]))
        self.assertEqual(result['messages'], [{'bits':'10','count':2,'bit_length':2}])

    def test_empty_batches_exact_builds_types_and_freshness(self):
        for data, messages in (([], [[], []]), ([{'symbol':'a','weight':1}], []),
                               ([{'symbol':'','weight':2},{'symbol':'x','weight':1}], [[''], ['x'], []])):
            expected_book = build_codebook(data, 2)
            with patch('codebook.build_codebook', wraps=build_codebook) as builder:
                first = encode_messages(data, 2, messages)
                builder.assert_called_once_with(data, 2)
            second = encode_messages(data, 2, messages)
            self.assertEqual(first['codebook'], expected_book)
            self.assertIsNot(first['messages'], messages)
            self.assertIsNot(first['messages'], second['messages'])
            self.assertIs(type(first['total_bits']), int)
            expected_records = [{'bits': ''.join(expected_book['codes'][symbol] for symbol in row), 'count': len(row),
                                 'bit_length': sum(len(expected_book['codes'][symbol]) for symbol in row)} for row in messages]
            self.assertEqual(first['messages'], expected_records)
            self.assertEqual(first['total_bits'], sum(row['bit_length'] for row in expected_records))
            for i, message in enumerate(messages):
                expected_bits = ''.join(expected_book['codes'][symbol] for symbol in message)
                self.assertEqual(first['messages'][i], {'bits':expected_bits,'count':len(message),'bit_length':len(expected_bits)})
                self.assertIs(type(first['messages'][i]['count']), int)
                self.assertIs(type(first['messages'][i]['bit_length']), int)
                self.assertIsNot(first['messages'][i], second['messages'][i])
        for messages in ({}, ['a'], [()]):
            with self.assertRaises(CodebookError):
                encode_messages([{'symbol':'a','weight':1}], 2, messages)

    def test_binding_limit_and_independent_full_codebook(self):
        for data, limit in (([{'symbol':s,'weight':w} for s,w in zip('abcd',[100,2,1,1])],2),
                            ([{'symbol':'%02d' % i,'weight':1} for i in range(40)],6)):
            expected = build_codebook(data, limit)
            message = [row['symbol'] for row in reversed(data)]
            result = encode_messages(data, limit, [message])
            self.assertEqual(result['codebook'], expected)
            bits = ''.join(expected['codes'][symbol] for symbol in message)
            self.assertEqual(result['messages'], [{'bits':bits,'count':len(message),'bit_length':len(bits)}])


if __name__ == '__main__':
    unittest.main()
