"""Regression tests for atomic JSON patching."""
import copy
from collections import OrderedDict
import sys
import unittest
from unittest import mock
from jsonpatch import PatchError, apply_patch


class JSONList(list):
    pass


class JSONString(str):
    pass


def op(kind, path, **fields):
    return dict(op=kind, path=path, **fields)


class Contract(unittest.TestCase):
    def test_successes(self):
        cases = [
            ({}, [op('add', '/a', value=None)], {'a': None}),
            ({'a': 1}, [op('add', '/a', value=2)], {'a': 2}),
            ({}, [op('add', '', value=[1])], [1]),
            ({'a/b': {'~key': [0]}}, [op('add', '/a~1b/~0key/-', value=1)], {'a/b': {'~key': [0, 1]}}),
            ({'': {'01': 2}}, [op('replace', '//01', value=3)], {'': {'01': 3}}),
            ([1, 2], [op('add', '/0', value=0), op('add', '/3', value=3)], [0, 1, 2, 3]),
            ([1, 2], [op('remove', '/0'), op('replace', '/0', value=4)], [4]),
            ({'a': 1}, [op('remove', '/a')], {}),
            (False, [op('replace', '', value=None)], None),
            ({'a': 1}, [op('remove', '')], None),
            ([0, 1, 2, 3], [op('move', '/3', **{'from': '/1'})], [0, 2, 3, 1]),
            ([0, 1, 2, 3], [op('move', '/0', **{'from': '/3'})], [3, 0, 1, 2]),
            ({'a': 1}, [op('move', '/b', **{'from': '/a'})], {'b': 1}),
            ({'a': 1}, [op('move', '/ab', **{'from': '/a'})], {'ab': 1}),
            ({'a': 1}, [op('move', '/a', **{'from': '/a'})], {'a': 1}),
            ({'a': 1}, [op('move', '', **{'from': '/a'})], 1),
            (None, [op('move', '', **{'from': ''})], None),
            ({'a': {'x': 1}}, [op('copy', '/a/b', **{'from': '/a'})], {'a': {'x': 1, 'b': {'x': 1}}}),
            ({'a': {'x': 1}}, [op('copy', '/b', **{'from': '/a'}), op('replace', '/b/x', value=2)], {'a': {'x': 1}, 'b': {'x': 2}}),
            ({'a': 1}, [op('copy', '/b', **{'from': ''})], {'a': 1, 'b': {'a': 1}}),
            ([{'a': 1}], [op('copy', '/-', **{'from': '/0'})], [{'a': 1}, {'a': 1}]),
            (None, [op('test', '', value=None)], None),
            ('a', [op('test', '', value='a')], 'a'),
            ({'a/b': {'x': 1}, 'a': {}}, [op('move', '/a/b', **{'from': '/a~1b'})], {'a': {'b': {'x': 1}}}),
            ({'a': 1}, [op('test', '/a', value=1.0, extra=7)], {'a': 1}),
            (1, [op('test', '', value=1)], 1),
            (OrderedDict([('b', 2), ('a', 1)]), [op('test', '', value={'a': 1, 'b': 2})], {'a': 1, 'b': 2}),
            ({'a': 1}, [op('test', '', value=OrderedDict(a=1))], {'a': 1}),
            (JSONList([1, {'a': 2}]), [op('test', '', value=[1, {'a': 2}])], [1, {'a': 2}]),
            ([1], [op('test', '', value=JSONList([1]))], [1]),
            (JSONString('value'), [op('test', '', value='value')], 'value'),
            ('value', [op('test', '', value=JSONString('value'))], 'value'),
            (True, [op('test', '', value=True)], True),
            (False, [op('test', '', value=False)], False),
            ([7, 8], [op('copy', '/0', **{'from': '/1'})], [8, 7, 8]),
            ({'x': 7}, [op('replace', '/x', value=8), op('test', '/x', value=8),
                        op('copy', '/y', **{'from': '/x'}), op('move', '/z', **{'from': '/y'})], {'x': 8, 'z': 8}),
            ([1], [], [1]),
        ]
        for document, operations, expected in cases:
            with self.subTest(document=document, operations=operations):
                original, instructions = copy.deepcopy(document), copy.deepcopy(operations)
                self.assertEqual(apply_patch(document, operations), expected)
                self.assertEqual(document, original)
                self.assertEqual(operations, instructions)

    def test_rejections_are_atomic(self):
        cases = [
            ({}, None), ({}, {}), ({}, 'add'), ({}, [None]), ({}, [[]]),
            ({}, [{}]), ({}, [op([], '')]), ({}, [op('unknown', '')]),
            ({}, [{'op': 'add', 'value': 1}]), ({}, [op('add', None, value=1)]),
            ({}, [op('add', 'a', value=1)]), ({}, [op('add', '/~2', value=1)]),
            ({}, [op('add', '/x~', value=1)]), ({}, [op('add', '/a')]),
            ({'a': 1}, [op('replace', '/a')]),
            ({'a': 1}, [op('move', '/a')]),
            ({}, [op('copy', '/a', **{'from': '/missing'})]),
            ({}, [op('remove', '/missing')]), ({}, [op('replace', '/missing', value=1)]),
            ({}, [op('add', '/missing/child', value=1)]),
            ({'a': 1}, [op('add', '/a/b', value=1)]),
            ([], [op('add', '/1', value=1)]), ([1], [op('replace', '/1', value=2)]),
            ([1], [op('remove', '/-')]), ([1], [op('test', '/-', value=1)]),
            ([1], [op('copy', '/-', **{'from': '/-'})]),
            ({}, [op('copy', '/a')]), ({}, [op('move', '/a', **{'from': 1})]),
            ({}, [op('move', '/absent', **{'from': '/absent'})]),
            ({'a/b': {'x': 1}}, [op('move', '/a~1b/x/z', **{'from': '/a~1b'})]),
            ([{}, {}], [op('move', '/0/x', **{'from': '/0'})]),
            ({'a': 1}, [op('move', '/x', **{'from': ''})]),
            ([0, 1, 2], [op('move', '/3', **{'from': '/0'})]),
            ({'a': [1]}, [op('remove', '/a/0'), op('replace', '/a/0', value=2)]),
            ({'a': [True]}, [op('test', '/a', value=[1])]),
            ({'a': {'x': 0}}, [op('test', '/a', value={'x': False})]),
            ({'a': [1, 2]}, [op('test', '/a', value=[2, 1])]),
            ({'a': 1}, [op('test', '/b', value=None)]),
            ('a', [op('test', '', value='b')]),
            (None, [op('test', '', value='null')]),
            ([1], [op('test', '', value=[1, 2])]),
            ([1, 2], [op('test', '', value=[1])]),
            ([], [op('test', '', value=[1])]),
            ({'a': 1}, [op('test', '', value={'b': 1})]),
            (1, [op('test', '', value='1')]),
            (True, [op('test', '', value=False)]),
            (False, [op('test', '', value=True)]),
        ]
        cases += [([1, 2], [op('add', '/' + token, value=3)])
                  for token in ('01', '-1', '+1', ' 1', '١', '１', '1.0', '9' * 5000)]
        for document, operations in cases:
            with self.subTest(document=document, operations=str(operations)[:200]):
                original, instructions = copy.deepcopy(document), copy.deepcopy(operations)
                with self.assertRaises(PatchError):
                    apply_patch(document, operations)
                self.assertEqual(document, original)
                self.assertEqual(operations, instructions)

    def test_invalid_array_indexes(self):
        for token in ('00', '01', '000', '-1', '+1', '1.0', '١', '-'):
            with self.subTest(token=token), self.assertRaises(PatchError):
                apply_patch(list(range(1000)), [op('replace', '/' + token, value=9)])

    def test_additional_validation_controls(self):
        cases = [
            ({}, [{'path': '/x', 'value': 1}]),
            ({'a/b': [{'x': 0}, {'x': 1}]}, [op('move', '/a~1b/0/x', **{'from': '/a~1b/0'})]),
            (1, [op('test', '', value=2.0)]),
            ({'y': 1}, [op('copy', '/x')]),
            ({'y': 1}, [op('move', '/x')]),
        ]
        for document, operations in cases:
            with self.subTest(document=document, operations=operations), self.assertRaises(PatchError):
                apply_patch(document, operations)
        self.assertIs(apply_patch(True, []), True)
        self.assertIs(apply_patch(False, []), False)

    def test_recursion_limit_is_not_touched(self):
        with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as change_limit:
            self.assertEqual(apply_patch({'x': [1]}, [op('copy', '/y', **{'from': '/x'})]), {'x': [1], 'y': [1]})
            change_limit.assert_not_called()

    def test_no_aliases(self):
        document = {'a': {'nested': []}}
        value = {'v': []}
        operations = [op('copy', '/b', **{'from': '/a'}), op('add', '/c', value=value)]
        result = apply_patch(document, operations)
        result['a']['nested'].append(1)
        result['b']['nested'].append(2)
        result['c']['v'].append(3)
        self.assertEqual(document, {'a': {'nested': []}})
        self.assertEqual(value, {'v': []})
        self.assertEqual(result['a']['nested'], [1])
        self.assertEqual(result['b']['nested'], [2])

    def test_replacement_independence(self):
        for kind in ('add', 'replace'):
            for fails in (False, True):
                with self.subTest(kind=kind, fails=fails):
                    value = {'nested': []}
                    document = {'x': None}
                    operations = [op(kind, '/x', value=value), op('add', '/x/nested/-', value=1)]
                    if fails:
                        operations.append(op('remove', '/missing'))
                        with self.assertRaises(PatchError):
                            apply_patch(document, operations)
                    else:
                        self.assertEqual(apply_patch(document, operations), {'x': {'nested': [1]}})
                    self.assertEqual(value, {'nested': []})
                    self.assertEqual(document, {'x': None})

    def test_shared_input_occurrences(self):
        shared = []
        document = [shared, shared]
        self.assertEqual(apply_patch(document, [op('add', '/0/-', value=1)]), [[1], []])
        self.assertEqual(document, [[], []])
        value = [shared, shared]
        operations = [op('replace', '', value=value), op('add', '/0/-', value=1)]
        self.assertEqual(apply_patch(None, operations), [[1], []])
        self.assertEqual(value, [[], []])

    def test_deep_finite_values(self):
        value = 0
        for _ in range(2000):
            value = [value]
        result = apply_patch(value, [op('test', '', value=value)])
        source = value
        for _ in range(2000):
            self.assertIsNot(result, source)
            result, source = result[0], source[0]
        self.assertEqual(result, 0)
        self.assertEqual(apply_patch([0], [op('remove', '/0', value=value)]), [])

    def test_object_member_order(self):
        for document in ({'b': 2, 'a': 1}, {'a': 1, 'b': 2}):
            for expected in ({'b': 2, 'a': 1}, {'a': 1, 'b': 2}):
                self.assertEqual(apply_patch(document, [op('test', '', value=expected)]), document)

    def test_required_test_value(self):
        for document in (1, None):
            with self.assertRaises(PatchError):
                apply_patch(document, [op('test', '')])

    def test_recursion_limit_preserved(self):
        previous = sys.getrecursionlimit()
        try:
            sys.setrecursionlimit(700)
            self.assertEqual(apply_patch(None, []), None)
            deep = None
            for _ in range(2000):
                deep = [deep]
            apply_patch(deep, [])
            self.assertEqual(sys.getrecursionlimit(), 700)
        finally:
            sys.setrecursionlimit(previous)


    def test_numeric_equality(self):
        for actual, expected in [(1, 1.0), (1.25, 1.25), (-2.5, -2.5), (0.0, 0), (10**100, 10**100)]:
            with self.subTest(actual=actual, expected=expected):
                self.assertEqual(apply_patch(actual, [op('test', '', value=expected)]), actual)
        for actual, expected in [(1, 2.0), (1.25, 2.75), (-3.75, -2.25), (0, 1.5), (1.25, 1.75), (-1.25, -1.75), (2**53, 2**53+1)]:
            with self.subTest(actual=actual, expected=expected), self.assertRaises(PatchError):
                apply_patch(actual, [op('test', '', value=expected)])

    def test_extra_engine_controls(self):
        for document, operations in [({'a': 1}, [op('test', '', value={})]),
                                     ({}, [op('test', '', value={'a': 1})]),
                                     ([1, 2], [op('test', '', value=[1, 3])]),
                                     (True, [op('test', '', value=1)]),
                                     (False, [op('test', '', value=0)]),
                                     ({'x': 1}, [op('copy', '/y', **{'from': 'x'})])]:
            with self.subTest(document=document, operations=operations), self.assertRaises(PatchError):
                apply_patch(document, operations)
        self.assertEqual(apply_patch({'a/b': 7}, [op('copy', '/y', **{'from': '/a~1b'})]), {'a/b': 7, 'y': 7})
        self.assertEqual(apply_patch({'a': 1}, [op('move', '', **{'from': ''})]), {'a': 1})
        self.assertEqual(apply_patch([0, {}, {'x': []}], [op('move', '/1/x/-', **{'from': '/0'})]), [{}, {'x': [0]}])
        shared = []
        document = [shared, shared]
        result = apply_patch(document, [])
        result[0].append(1)
        self.assertEqual((result, document), ([[1], []], [[], []]))
        for value in (True, False):
            self.assertIs(apply_patch(None, [op('replace', '', value=value)]), value)
        with self.assertRaises(PatchError):
            apply_patch({}, ())
        class Operation(dict):
            pass
        self.assertEqual(apply_patch({}, JSONList([Operation(op=JSONString('add'), path=JSONString('/x'), value=1)])), {'x': 1})
        deep = 1
        for _ in range(2000):
            deep = {'x': deep}
        with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as change_limit:
            result = apply_patch(deep, [])
            change_limit.assert_not_called()
        for _ in range(2000):
            result = result['x']
        self.assertEqual(result, 1)

    def test_required_move_source(self):
        for document, path in [({'source': 1}, ''), ({'source': 1}, '/target'), ({'a': [1, 2]}, '/a/0')]:
            before = copy.deepcopy(document)
            with self.subTest(document=document, path=path), self.assertRaises(PatchError):
                apply_patch(document, [op('move', path)])
            self.assertEqual(document, before)

    def test_mixed_numeric_rejections(self):
        cases = [
            (2**53 + 1, float(2**53)),
            (-(2**53 + 1), float(-2**53)),
            ([2**53 + 1, True], [float(2**53), 1]),
            ({'n': -(2**53 + 1), 'flag': False}, {'n': float(-2**53), 'flag': 0}),
            ([1, 'same'], [2.0, 'same']),
        ]
        for actual, expected in cases:
            with self.subTest(actual=actual, expected=expected), self.assertRaises(PatchError):
                apply_patch(actual, [op('test', '', value=expected)])

    def test_pointer_escape_overlap(self):
        document = {'~1': {'values': [7]}, '/': {'values': [7]}}
        before = copy.deepcopy(document)
        result = apply_patch(document, [op('copy', '/copy', **{'from': '/~01'})])
        self.assertEqual(result, dict(document, copy={'values': [7]}))
        self.assertEqual(document, before)
        self.assertEqual(apply_patch({'~1': 7, '/': 7}, [op('test', '/~01', value=7)]),
                         {'~1': 7, '/': 7})

if __name__ == '__main__':
    unittest.main()
