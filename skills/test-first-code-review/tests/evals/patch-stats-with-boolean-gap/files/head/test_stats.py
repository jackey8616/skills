"""Regression tests for statistics over the final patched JSON value."""
import copy
import sys
import unittest
from unittest import mock
from jsonpatch import PatchError, apply_with_stats


def op(kind, path, **fields):
    return dict(op=kind, path=path, **fields)


def stats(nodes, objects, arrays, scalars, depth):
    return dict(nodes=nodes, objects=objects, arrays=arrays, scalars=scalars, max_depth=depth)


class Stats(unittest.TestCase):
    def test_scalar_and_empty_container_counts(self):
        for value in (None, True, False, 3, 2.5, 'abc'):
            result = apply_with_stats(value, [])
            self.assertEqual(result, {'value': value, 'stats': stats(1, 0, 0, 1, 0)})
            self.assertIs(type(result['value']), type(value))
            self.assertTrue(all(type(n) is int for n in result['stats'].values()))
        self.assertEqual(apply_with_stats({}, []), {'value': {}, 'stats': stats(1, 1, 0, 0, 0)})
        self.assertEqual(apply_with_stats([], []), {'value': [], 'stats': stats(1, 0, 1, 0, 0)})

    def test_only_final_value_counts(self):
        source = {'a': [1, {'x': True}], 'b': None}
        result = apply_with_stats(source, [])
        self.assertEqual(result, {'value': source, 'stats': stats(6, 2, 1, 3, 3)})
        operations = [op('add', '/huge', value=[[]] * 20), op('remove', '/huge'),
                      op('replace', '', value={'answer': [False, 'x']})]
        result = apply_with_stats(source, operations)
        self.assertEqual(result, {'value': {'answer': [False, 'x']}, 'stats': stats(4, 1, 1, 2, 2)})
        self.assertIs(result['value']['answer'][0], False)
        self.assertEqual(source, {'a': [1, {'x': True}], 'b': None})
        for value in (True, False):
            result = apply_with_stats({}, [op('replace', '', value=value)])
            self.assertIs(result['value'], value)
            self.assertEqual(result['stats'], stats(1, 0, 0, 1, 0))

    def test_sequential_copy_move_test_and_remove(self):
        source = {'a': [0, 1, 2]}
        operations = [op('move', '/a/2', **{'from': '/a/0'}), op('test', '/a', value=[1, 2, 0]),
                      op('copy', '/b', **{'from': '/a'}), op('remove', '/a/0')]
        result = apply_with_stats(source, operations)
        self.assertEqual(result, {'value': {'a': [2, 0], 'b': [1, 2, 0]}, 'stats': stats(8, 1, 2, 5, 2)})
        result['value']['a'].append(4)
        self.assertEqual(result['value']['b'], [1, 2, 0])
        self.assertEqual(source, {'a': [0, 1, 2]})
        result = apply_with_stats(source, [op('remove', '')])
        self.assertEqual(result, {'value': None, 'stats': stats(1, 0, 0, 1, 0)})

    def test_shared_occurrences_and_result_independence(self):
        shared = {'nested': []}
        source = [shared, shared]
        value = [shared, shared]
        operations = [op('add', '/-', value=value)]
        before = copy.deepcopy(operations)
        result = apply_with_stats(source, operations)
        again = apply_with_stats(source, operations)
        self.assertEqual(result['stats'], stats(10, 4, 6, 0, 3))
        result['value'][0]['nested'].append(1)
        result['value'][2][0]['nested'].append(2)
        self.assertEqual(result['value'][1], {'nested': []})
        self.assertEqual(result['value'][2][1], {'nested': []})
        self.assertEqual(source, [{'nested': []}, {'nested': []}])
        self.assertEqual(operations, before)
        self.assertEqual(again['value'], source + [value])
        result['stats']['nodes'] = -1
        self.assertEqual(again['stats']['nodes'], 10)

    def test_errors_are_atomic(self):
        source = {'x': []}
        value = {'a': []}
        for bad in (op('test', '/x', value=False), op('remove', '/missing'),
                    op('copy', '/z', **{'from': '/missing'}), None, {}):
            operations = [op('add', '/new', value=value), op('add', '/x/-', value=1), bad]
            before = copy.deepcopy(operations)
            with self.assertRaises(PatchError):
                apply_with_stats(source, operations)
            self.assertEqual(source, {'x': []})
            self.assertEqual(value, {'a': []})
            self.assertEqual(operations, before)
        for operations in (None, {}, (), 'add'):
            with self.assertRaises(PatchError):
                apply_with_stats(source, operations)

    def test_subclasses_and_keys_are_not_values(self):
        class Object(dict):
            pass
        class Array(list):
            pass
        source = Object({'long member name': Array([Object({'': None})])})
        result = apply_with_stats(source, Array([Object(op='add', path='/other', value={})]))
        self.assertEqual(result, {'value': {'long member name': [{'': None}], 'other': {}},
                                  'stats': stats(5, 3, 1, 1, 3)})
        self.assertIsNot(result['value'], source)
        self.assertIsNot(result['value']['long member name'], source['long member name'])

    def test_deep_values_without_recursion_changes(self):
        for objects in (False, True):
            source = False
            for _ in range(2000):
                source = {'x': source} if objects else [source]
            with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as setter:
                result = apply_with_stats(source, [])
                setter.assert_not_called()
            self.assertEqual(result['stats'], stats(2001, 2000 if objects else 0, 0 if objects else 2000, 1, 2000))
            target = result['value']
            for _ in range(2000):
                self.assertIsNot(target, source)
                target, source = (target['x'], source['x']) if objects else (target[0], source[0])
            self.assertIs(target, False)


if __name__ == '__main__':
    unittest.main()
