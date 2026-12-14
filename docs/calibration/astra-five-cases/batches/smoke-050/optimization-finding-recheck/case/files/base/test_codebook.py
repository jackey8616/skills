"""Contract checks use finite length enumeration, not the solver's algorithm."""
import copy
import itertools
import random
import unittest
from codebook import CodebookError, build_codebook


def entries(weights, names=None):
    names = names if names is not None else [chr(97 + i) for i in range(len(weights))]
    return [{'symbol': name, 'weight': weight} for name, weight in zip(names, weights)]


def exhaustive(data, limit):
    weights = {entry['symbol']: entry['weight'] for entry in data}
    names = sorted(weights)
    if len(names) < 2:
        return (0,) * len(names)
    best = None
    for lengths in itertools.product(range(1, limit + 1), repeat=len(names)):
        if sum(2 ** (limit - length) for length in lengths) != 2 ** limit:
            continue
        candidate = sum(weights[name] * length for name, length in zip(names, lengths)), lengths
        if best is None or candidate < best:
            best = candidate
    return None if best is None else best[1]


class Contract(unittest.TestCase):
    def validate(self, data, limit, result):
        weights = {entry['symbol']: entry['weight'] for entry in data}
        names = sorted(weights)
        self.assertIsInstance(result, dict)
        self.assertEqual(set(result), {'codes', 'lengths', 'cost'})
        self.assertIsInstance(result['codes'], dict)
        self.assertIsInstance(result['lengths'], list)
        self.assertIsNot(result, result['codes'])
        for pair in result['lengths']:
            self.assertIsInstance(pair, tuple)
            self.assertEqual(len(pair), 2)
        self.assertEqual([name for name, length in result['lengths']], names)
        self.assertEqual(set(result['codes']), set(names))
        self.assertIsInstance(result['cost'], int)
        self.assertNotIsInstance(result['cost'], bool)
        for name, length in result['lengths']:
            self.assertIsInstance(length, int)
            self.assertNotIsInstance(length, bool)
            self.assertGreaterEqual(length, 0 if len(names) < 2 else 1)
            self.assertLessEqual(length, limit)
            word = result['codes'][name]
            self.assertIsInstance(word, str)
            self.assertEqual(len(word), length)
            self.assertTrue(set(word) <= {'0', '1'})
        words = list(result['codes'].values())
        for i, word in enumerate(words):
            for j, other in enumerate(words):
                if i != j:
                    self.assertFalse(word.startswith(other))
        if names:
            self.assertEqual(sum(2 ** (limit - length) for name, length in result['lengths']), 2 ** limit)
        self.assertEqual(result['cost'], sum(weights[name] * length for name, length in result['lengths']))
        ordered = sorted(result['lengths'], key=lambda pair: (pair[1], pair[0]))
        if len(ordered) > 1:
            first, first_length = ordered[0]
            self.assertEqual(result['codes'][first], '0' * first_length)
            for (before, size), (after, next_size) in zip(ordered, ordered[1:]):
                expected = (int(result['codes'][before], 2) + 1) * 2 ** (next_size - size)
                self.assertEqual(int(result['codes'][after], 2), expected)

    def solve(self, data, limit):
        before = copy.deepcopy(data)
        result = build_codebook(data, limit)
        self.assertEqual(data, before)
        self.validate(data, limit, result)
        return result

    def test_weighted_optimum_and_binding_limit(self):
        self.assertEqual(self.solve(entries([4, 2, 1]), 2), {
            'codes': {'a': '0', 'b': '10', 'c': '11'},
            'lengths': [('a', 1), ('b', 2), ('c', 2)], 'cost': 10})
        self.assertEqual(self.solve(entries([100, 2, 1, 1]), 2), {
            'codes': {'a': '00', 'b': '01', 'c': '10', 'd': '11'},
            'lengths': [('a', 2), ('b', 2), ('c', 2), ('d', 2)], 'cost': 208})

    def test_global_ties_choose_the_full_length_signature(self):
        cases = [(4, 3, [1, 2, 3, 3]), (5, 3, [1, 3, 3, 3, 3]),
                 (6, 3, [2, 2, 3, 3, 3, 3]), (7, 3, [2, 3, 3, 3, 3, 3, 3])]
        for count, limit, expected in cases:
            with self.subTest(count=count, limit=limit):
                result = self.solve(entries([0] * count), limit)
                self.assertEqual([length for name, length in result['lengths']], expected)
        self.assertEqual(self.solve(entries([1, 1, 1]), 2)['lengths'], [('a', 1), ('b', 2), ('c', 2)])
        self.assertEqual(self.solve(entries([1, 1, 1, 2]), 3)['lengths'],
                         [('a', 2), ('b', 2), ('c', 2), ('d', 2)])

    def test_exact_integer_optimization_and_total(self):
        large = 2 ** 60
        result = self.solve(entries([large, large + 1, large + 1]), 2)
        self.assertEqual(result['lengths'], [('a', 2), ('b', 1), ('c', 2)])
        self.assertEqual(result['cost'], 5 * large + 3)

    def test_canonical_words_and_ordinary_name_order(self):
        result = self.solve(entries([1, 1, 1, 1], ['z', '', 'a', 'A']), 2)
        self.assertEqual(result['codes'], {'': '00', 'A': '01', 'a': '10', 'z': '11'})
        self.assertEqual(result['lengths'], [('', 2), ('A', 2), ('a', 2), ('z', 2)])

    def test_zero_weights_are_retained(self):
        result = self.solve(entries([0, 10, 0]), 2)
        self.assertEqual(result['lengths'], [('a', 2), ('b', 1), ('c', 2)])
        self.assertEqual(result['codes'], {'a': '10', 'b': '0', 'c': '11'})
        self.assertEqual(self.solve(entries([0], ['']), 0)['codes'], {'': ''})

    def test_empty_and_singleton_exact_result_types(self):
        for limit in (0, 1, 40):
            self.assertEqual(self.solve([], limit), {'codes': {}, 'lengths': [], 'cost': 0})
            self.assertEqual(self.solve(entries([123]), limit), {
                'codes': {'a': ''}, 'lengths': [('a', 0)], 'cost': 0})

    def test_fresh_results_and_input_independence(self):
        for data in ([], entries([0]), entries([3, 1, 2])):
            before = copy.deepcopy(data)
            first, second = self.solve(data, 3), self.solve(data, 3)
            expected = copy.deepcopy(second)
            self.assertIsNot(first, second)
            self.assertIsNot(first['codes'], second['codes'])
            self.assertIsNot(first['lengths'], second['lengths'])
            self.assertIsNot(first['lengths'], data)
            first['codes']['caller mutation'] = '111'
            first['lengths'].append(('caller mutation', 3))
            self.assertEqual(data, before)
            self.assertEqual(second, expected)
            self.assertEqual(self.solve(data, 3), expected)

    def test_validation_and_failure_preservation(self):
        malformed = [None, {}, (), 'x', [None], [[]], [{}], [{'symbol': 'a'}],
                     [{'weight': 1}], entries([1, 2], ['a', 'a']), entries([-1]),
                     entries([True]), entries([1.5]), entries(['1']), entries([None]),
                     entries([1], [1]), entries([1], [[]]),
                     entries([1] * 41, [str(i) for i in range(41)]),
                     entries([1, -1]), entries([1, 2, 3], ['a', 'b', 'a'])]
        for data in malformed:
            with self.subTest(data=data):
                before = copy.deepcopy(data)
                with self.assertRaises(CodebookError):
                    build_codebook(data, 4)
                self.assertEqual(data, before)
        for limit in (-1, 41, True, 1.5, None, '2'):
            with self.subTest(limit=limit):
                with self.assertRaises(CodebookError):
                    build_codebook([], limit)

    def test_infeasible_limits_and_exact_capacity(self):
        for count, limit in ((2, 0), (3, 1), (5, 2), (40, 5)):
            data = entries([1] * count, [str(i) for i in range(count)])
            before = copy.deepcopy(data)
            with self.assertRaises(CodebookError):
                build_codebook(data, limit)
            self.assertEqual(data, before)
        self.assertEqual(self.solve(entries([1, 1]), 1)['codes'], {'a': '0', 'b': '1'})

    def test_subclasses_extras_and_input_permutation(self):
        class Array(list):
            pass
        class Object(dict):
            pass
        class Text(str):
            pass
        class Integer(int):
            pass
        data = Array([Object(symbol=Text('z'), weight=Integer(5), ignored={'x': [1]}),
                      Object(symbol=Text(''), weight=Integer(2)),
                      Object(symbol=Text('A'), weight=Integer(3))])
        expected = self.solve(data, Integer(3))
        for order in itertools.permutations(data):
            self.assertEqual(self.solve(Array(order), Integer(3)), expected)

    def test_independent_exhaustive_small_instances(self):
        randomizer = random.Random(15847)
        for count in range(7):
            for limit in range(5):
                for _ in range(12):
                    data = entries([5 ** exponent for exponent in randomizer.sample(range(12), count)],
                                   [str(i) for i in range(count)])
                    randomizer.shuffle(data)
                    expected = exhaustive(data, limit)
                    if expected is None:
                        with self.assertRaises(CodebookError):
                            build_codebook(data, limit)
                    else:
                        result = self.solve(data, limit)
                        self.assertEqual(tuple(length for name, length in result['lengths']), expected)

    def test_full_bounds_and_large_integer_weights(self):
        names = ['%02d' % index for index in range(40)]
        result = self.solve(entries([0] * 40, names), 40)
        self.assertEqual([length for name, length in result['lengths']], list(range(1, 39)) + [39, 39])
        randomizer = random.Random(40)
        weights = [2 ** 1024 + randomizer.randrange(100) for _ in range(40)]
        short = set(sorted(range(40), key=lambda i: (-weights[i], names[i]))[:24])
        expected = [(names[i], 5 if i in short else 6) for i in range(40)]
        for limit in (6, 12, 40):
            result = self.solve(entries(weights, names), limit)
            self.assertEqual(result['lengths'], expected)


if __name__ == '__main__':
    unittest.main()
