"""Small independent recursive oracle and direct deep/identity probes."""
import copy
from itertools import product
import sys
import unittest
from unittest import mock
from mergepatch import merge_patch


def oracle(document, patch):
    if not isinstance(patch, dict):
        return copy.deepcopy(patch)
    result = copy.deepcopy(document) if isinstance(document, dict) else {}
    for key, value in patch.items():
        if value is None:
            result.pop(key, None)
        else:
            result[key] = oracle(result.get(key), value)
    return result


def exact_json(value):
    if isinstance(value, dict):
        return ('object', sorted((key, exact_json(child)) for key, child in value.items()))
    if isinstance(value, list):
        return ('array', [exact_json(child) for child in value])
    if isinstance(value, bool):
        return ('bool', value)
    if value is None:
        return ('null',)
    if isinstance(value, str):
        return ('string', value)
    return ('number', value)


class Contract(unittest.TestCase):
    def test_small_cross_product(self):
        values = [None, False, True, 0, 1.5, '', 'x', [], [None], [False, 1], {},
                  {'x': None}, {'x': False}, {'x': []}, {'x': {'a': 1}},
                  {'x': {'a': None, 'b': [None, True]}}, {'': {'01': 0}},
                  {'a': 1, 'b': 2}, {'a': None, 'c': 3}, {'x': [1, 2]}]
        for document, patch in product(values, repeat=2):
            with self.subTest(document=document, patch=patch):
                before = copy.deepcopy((document, patch))
                expected = oracle(document, patch)
                self.assertEqual(exact_json(merge_patch(document, patch)), exact_json(expected))
                self.assertEqual((document, patch), before)

    def test_nested_deletion_and_array_data(self):
        document = {'obj': {'keep': [1], 'remove': 2}, 'array': [1, 2], 'stay': {'v': []}}
        patch = {'obj': {'remove': None, 'add': {'gone': None, 'keep': 3}},
                 'array': [None, {'remove': None}], 'missing': None}
        before = copy.deepcopy((document, patch))
        self.assertEqual(merge_patch(document, patch), {
            'obj': {'keep': [1], 'add': {'keep': 3}},
            'array': [None, {'remove': None}], 'stay': {'v': []}})
        self.assertEqual((document, patch), before)
        self.assertEqual(merge_patch([1, 2], {'x': {'y': 3}}), {'x': {'y': 3}})
        self.assertEqual(merge_patch({'x': [1, 2]}, {'x': {}}), {'x': {}})
        self.assertEqual(merge_patch({'x': 1}, {'x': False}), {'x': False})
        self.assertIs(merge_patch({'x': 1}, None), None)

    def test_empty_patch_and_untouched_independence(self):
        for patch in ({}, {'new': 1}):
            shared = {'v': []}
            document = {'left': shared, 'right': shared}
            result = merge_patch(document, patch)
            result['left']['v'].append(1)
            self.assertEqual(document, {'left': {'v': []}, 'right': {'v': []}})
            self.assertEqual(result['right'], {'v': []})
            self.assertIsNot(result, document)
            other = merge_patch(document, patch)
            other['right']['v'].append(2)
            self.assertEqual(result['right'], {'v': []})

    def test_replacement_independence_and_occurrences(self):
        for nested in (False, True):
            shared = {'v': []}
            replacement = [shared, shared]
            patch = {'x': replacement} if nested else replacement
            result = merge_patch({'old': []}, patch)
            target = result['x'] if nested else result
            target[0]['v'].append(1)
            self.assertEqual(target[1], {'v': []})
            self.assertEqual(shared, {'v': []})
            self.assertEqual(replacement, [{'v': []}, {'v': []}])
        shared = {'v': []}
        patch = {'left': shared, 'right': shared}
        result = merge_patch({}, patch)
        result['left']['v'].append(2)
        self.assertEqual(result['right'], {'v': []})
        self.assertEqual(shared, {'v': []})

    def test_json_kinds_and_subclasses(self):
        class Object(dict):
            pass
        class Array(list):
            pass
        class String(str):
            pass
        self.assertEqual(merge_patch(Object(x=Object(a=1)), Object(x=Object(b=2))), {'x': {'a': 1, 'b': 2}})
        value = Array([String('x'), True, False, 0, None])
        result = merge_patch({}, value)
        self.assertEqual(result, ['x', True, False, 0, None])
        self.assertIsNot(result, value)
        self.assertIs(result[1], True)
        self.assertIs(result[2], False)
        for flag in (True, False):
            self.assertIs(merge_patch({}, flag), flag)
            self.assertIs(merge_patch({}, {'v': flag})['v'], flag)
            self.assertIs(merge_patch({'v': flag}, {})['v'], flag)

    def test_deep_merge_copy_and_recursion_limit(self):
        document, patch = {'keep': [], 'remove': 1}, {'remove': None, 'add': True}
        for _ in range(2000):
            document, patch = {'x': document}, {'x': patch}
        with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as change_limit:
            result = merge_patch(document, patch)
            change_limit.assert_not_called()
        current, old, changes = result, document, patch
        for _ in range(2000):
            self.assertIsNot(current, old)
            self.assertIsNot(current, changes)
            current, old, changes = current['x'], old['x'], changes['x']
        self.assertEqual(current, {'keep': [], 'add': True})
        self.assertIs(current['add'], True)
        current['keep'].append(7)
        self.assertEqual(old, {'keep': [], 'remove': 1})
        self.assertEqual(changes, {'remove': None, 'add': True})
        deep = []
        for _ in range(2000):
            deep = [deep]
        for document, patch in (({}, deep), ({'x': deep}, {})):
            with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as change_limit:
                result = merge_patch(document, patch)
                change_limit.assert_not_called()
            result = result['x'] if isinstance(result, dict) else result
            original = deep
            for _ in range(2000):
                self.assertIsNot(result, original)
                result, original = result[0], original[0]
            result.append(8)
            self.assertEqual(original, [])


if __name__ == '__main__':
    unittest.main()
