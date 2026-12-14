"""Independent recursive small-tree oracle and iterative deep/identity probes."""
import copy
from itertools import product
import sys
import unittest
from unittest import mock
from jsonmerge import merge_documents

ABSENT = object()


def canonical(value):
    if value is ABSENT:
        return ('absent',)
    if isinstance(value, dict):
        return ('object', tuple(sorted((key, canonical(child)) for key, child in value.items())))
    if isinstance(value, list):
        return ('array', tuple(canonical(child) for child in value))
    if isinstance(value, bool):
        return ('boolean', value)
    if isinstance(value, (int, float)):
        return ('number', value)
    if isinstance(value, str):
        return ('string', value)
    return ('null',)


def oracle(base, left, right, path=()):
    if canonical(left) == canonical(right):
        return (ABSENT if left is ABSENT else copy.deepcopy(left)), []
    if canonical(left) == canonical(base):
        return (ABSENT if right is ABSENT else copy.deepcopy(right)), []
    if canonical(right) == canonical(base):
        return (ABSENT if left is ABSENT else copy.deepcopy(left)), []
    if isinstance(left, dict) and isinstance(right, dict):
        old = base if isinstance(base, dict) else {}
        result, conflicts = {}, []
        for key in sorted(set(old) | set(left) | set(right)):
            value, findings = oracle(old.get(key, ABSENT), left.get(key, ABSENT), right.get(key, ABSENT), path + (key,))
            if value is not ABSENT:
                result[key] = value
            conflicts.extend(findings)
        return result, conflicts
    conflict = {'path': ''.join('/' + key.replace('~', '~0').replace('/', '~1') for key in path)}
    for name, value in [('base', base), ('left', left), ('right', right)]:
        conflict[name] = {'present': False} if value is ABSENT else {'present': True, 'value': copy.deepcopy(value)}
    return (ABSENT if base is ABSENT else copy.deepcopy(base)), [conflict]


def containers(value):
    result = []
    pending = [value]
    while pending:
        value = pending.pop()
        if isinstance(value, (dict, list)):
            result.append(id(value))
            pending.extend(value.values() if isinstance(value, dict) else value)
    return result


class Contract(unittest.TestCase):
    def check_case(self, base, left, right):
        before = canonical([base, left, right])
        expected_value, expected_conflicts = oracle(base, left, right)
        result = merge_documents(base, left, right)
        self.assertEqual(canonical(result), canonical({'value': expected_value, 'conflicts': expected_conflicts}))
        self.assertEqual(canonical([base, left, right]), before)
        identities = containers(result)
        self.assertEqual(len(identities), len(set(identities)))
        self.assertFalse(set(identities) & set(containers([base, left, right])))
        other = merge_documents(base, left, right)
        self.assertFalse(set(identities) & set(containers(other)))

    def test_small_cross_product(self):
        values = [None, False, 0, 1.0, 'x', [], [None], [True], {}, {'a': None}, {'a': 0}, {'a': 1}, {'b': False}, {'a': {'b': 1}}]
        for base, left, right in product(values, repeat=3):
            with self.subTest(base=base, left=left, right=right):
                self.check_case(base, left, right)

    def test_disjoint_changes_and_missing_null(self):
        cases = [({'a': 1, 'b': 2}, {'a': 3, 'b': 2}, {'a': 1, 'b': 4}),
                 ({'a': {'x': 1, 'y': 2}}, {'a': {'y': 2}}, {'a': {'x': 1, 'y': 3}}),
                 ({'a': None}, {}, {'a': 1}), ({}, {'a': None}, {'a': 1}),
                 ({'a': None}, {}, {'a': None}), ({'a': 1}, {}, {}),
                 (None, {'a': 1}, {'b': 2}), ([], {'a': None}, {'a': {}}),
                 ({'a': [1, 2]}, {'a': [3, 2]}, {'a': [1, 4]})]
        for args in cases:
            self.check_case(*args)
        result = merge_documents({}, {'a': None}, {'a': 1})
        self.assertEqual(result['value'], {})
        self.assertEqual(result['conflicts'][0]['base'], {'present': False})
        self.assertEqual(result['conflicts'][0]['left'], {'present': True, 'value': None})

    def test_pointer_escaping_and_decoded_order(self):
        base = {'~': 0, '/': 0, '': 0, 'a': {'x/y~z': 0}, 'a~': 0, 'a/': 0}
        left = {key: 1 for key in base}
        right = {key: 2 for key in base}
        left['a'] = {'x/y~z': 1}
        right['a'] = {'x/y~z': 2}
        self.check_case(base, left, right)
        result = merge_documents(base, left, right)
        self.assertEqual([row['path'] for row in result['conflicts']], ['/', '/~1', '/a/x~1y~0z', '/a~1', '/a~0', '/~0'])
        self.check_case({'x': {'a': 0}}, {'x': [1]}, {'x': {'a': 2}})
        self.assertEqual([row['path'] for row in merge_documents({'x': {'a': 0}}, {'x': [1]}, {'x': {'a': 2}})['conflicts']], ['/x'])

    def test_independent_results_and_snapshots(self):
        shared = {'v': []}
        for base, left, right in [({'old': 1}, [shared, shared], [shared, shared]),
                                  ([shared, shared], [shared, shared], {'changed': []}),
                                  ([shared, shared], {'changed': []}, [shared, shared]),
                                  ({'x': shared}, {'x': [1]}, {'x': [2]}),
                                  ({}, {'x': [shared, shared]}, {'x': {'a': shared}}),
                                  ({'a': shared, 'b': shared}, {'a': [1], 'b': [2]}, {'a': [3], 'b': [4]})]:
            self.check_case(base, left, right)
        base, left, right = {'x': {'v': []}}, {'x': [1]}, {'x': [2]}
        result = merge_documents(base, left, right)
        result['value']['x']['v'].append(1)
        self.assertEqual(result['conflicts'][0]['base']['value'], {'v': []})
        result['conflicts'][0]['base']['value']['v'].append(2)
        self.assertEqual(base, {'x': {'v': []}})
        self.assertEqual(result['value']['x'], {'v': [1]})

    def test_json_kinds_subclasses_and_representations(self):
        class Object(dict):
            pass
        class Array(list):
            pass
        class String(str):
            pass
        self.check_case(Object(a=1), Object(a=2), {'a': 1})
        self.check_case([], Array([1]), [1.0])
        self.check_case('old', String('new'), 'new')
        self.check_case({'a': 1, 'b': True}, {'b': True, 'a': 1.0}, {'a': 2, 'b': True})
        for args in [(0, True, 1), (False, 0, True), (None, True, True), (True, True, False)]:
            self.check_case(*args)
        self.assertIs(merge_documents(None, True, True)['value'], True)
        self.assertIs(merge_documents(False, True, 0)['conflicts'][0]['base']['value'], False)

    def test_deep_merge_and_conflicts(self):
        for leaves, expected in [(({}, {'l': 1}, {'r': 2}), {'l': 1, 'r': 2}), ((0, 1, 2), 0)]:
            base, left, right = leaves
            for _ in range(2000):
                base, left, right = {'x': base}, {'x': left}, {'x': right}
            with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as change_limit:
                result = merge_documents(base, left, right)
                change_limit.assert_not_called()
            value, original = result['value'], base
            for _ in range(2000):
                self.assertIsNot(value, original)
                value, original = value['x'], original['x']
            self.assertEqual(value, expected)
            if leaves[0] == 0:
                self.assertEqual(result['conflicts'], [{'path': '/x' * 2000, 'base': {'present': True, 'value': 0}, 'left': {'present': True, 'value': 1}, 'right': {'present': True, 'value': 2}}])
            else:
                self.assertEqual(result['conflicts'], [])
        deep = []
        for _ in range(2000):
            deep = [deep]
        result = merge_documents(None, deep, deep)
        value, original = result['value'], deep
        for _ in range(2000):
            self.assertIsNot(value, original)
            value, original = value[0], original[0]
        value.append(1)
        self.assertEqual(original, [])


if __name__ == '__main__':
    unittest.main()
