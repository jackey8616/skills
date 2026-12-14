"""Regression tests for independent named JSON documents."""
import copy
import sys
import unittest
from unittest import mock
from jsonpatch import PatchError, apply_named


def op(kind, path, **fields):
    return dict(op=kind, path=path, **fields)


class Named(unittest.TestCase):
    def test_complete_patch_for_each_name_in_order(self):
        documents = {'z': {'a': [0, 1, 2]}, '': {'a': [3, 4, 5]}, 'a': {'a': [6, 7, 8]}}
        operations = [op('move', '/a/2', **{'from': '/a/0'}),
                      op('copy', '/b', **{'from': '/a'}),
                      op('replace', '/b/0', value=True), op('test', '/b/0', value=True)]
        before = copy.deepcopy((documents, operations))
        result = apply_named(documents, operations)
        self.assertEqual(list(result), ['z', '', 'a'])
        self.assertEqual(result, {'z': {'a': [1, 2, 0], 'b': [True, 2, 0]},
                                  '': {'a': [4, 5, 3], 'b': [True, 5, 3]},
                                 'a': {'a': [7, 8, 6], 'b': [True, 8, 6]}})
        self.assertIs(result['']['b'][0], True)
        self.assertEqual((documents, operations), before)

    def test_root_kinds_and_successful_assertions(self):
        for value in (None, True, False, 1, 1.0, 'x', [], {}):
            with self.subTest(value=value):
                result = apply_named({'a': value, 'b': value}, [op('test', '', value=value)])
                for name in ('a', 'b'):
                    self.assertEqual(result[name], value)
                    self.assertIs(type(result[name]), type(value))
                self.assertEqual(apply_named({'a': value}, [op('remove', '')]), {'a': None})
        for value in (True, False, {'a': []}, [1]):
            result = apply_named({'x': 0, 'y': None}, [op('replace', '', value=value)])
            self.assertEqual(result, {'x': value, 'y': value})
            self.assertIs(type(result['x']), type(value))
        self.assertEqual(apply_named({'a': 1, 'b': 1.0}, [op('test', '', value=1.0)]), {'a': 1, 'b': 1.0})

    def test_independent_occurrences_operations_and_calls(self):
        shared = []
        documents = {'a': {'x': shared, 'y': shared}, 'b': {'x': shared, 'y': shared}}
        for operations in ([], [op('replace', '', value={'x': shared, 'y': shared})]):
            first = apply_named(documents, operations)
            second = apply_named(documents, operations)
            self.assertIsNot(first, second)
            first['a']['x'].append(1)
            self.assertEqual(first, {'a': {'x': [1], 'y': []}, 'b': {'x': [], 'y': []}})
            self.assertEqual(second, {'a': {'x': [], 'y': []}, 'b': {'x': [], 'y': []}})
            self.assertEqual(documents, {'a': {'x': [], 'y': []}, 'b': {'x': [], 'y': []}})
            self.assertEqual(shared, [])
            if operations:
                self.assertEqual(operations, [op('replace', '', value={'x': [], 'y': []})])
            first['added'] = []
            self.assertNotIn('added', documents)
            self.assertNotIn('added', second)

    def test_late_errors_leave_every_input_unchanged(self):
        documents = {'first': {'x': []}, 'second': {'x': []}}
        for bad in (None, {}, op('remove', '/absent'), op('test', '/x', value=False),
                    op('copy', '/z', **{'from': '/absent'}), op('add', '/~2', value=1)):
            operations = [op('add', '/x/-', value=1), bad]
            before = copy.deepcopy((documents, operations))
            with self.assertRaises(PatchError):
                apply_named(documents, operations)
            self.assertEqual((documents, operations), before)
        documents = {'first': {'x': []}, 'later': {'different': []}}
        operations = [op('add', '/x/-', value={'nested': []})]
        before = copy.deepcopy((documents, operations))
        with self.assertRaises(PatchError):
            apply_named(documents, operations)
        self.assertEqual((documents, operations), before)

    def test_outer_validation_and_empty_mapping(self):
        first, second, documents = apply_named({}, []), apply_named({}, [None, {}]), {}
        third = apply_named(documents, [])
        self.assertEqual((first, second, third), ({}, {}, {}))
        self.assertEqual(len({id(first), id(second), id(third), id(documents)}), 4)
        for bad in (None, [], (), 'x', 1, {1: None}, {'x': 1, None: 2}):
            with self.subTest(documents=bad), self.assertRaises(PatchError):
                apply_named(bad, [])
        for operations in (None, {}, (), 'add'):
            for documents in ({}, {'x': 1}):
                with self.subTest(operations=operations, documents=documents), self.assertRaises(PatchError):
                    apply_named(documents, operations)

    def test_ordinary_input_subclasses(self):
        class Object(dict):
            pass
        class Array(list):
            pass
        class String(str):
            pass
        documents = Object([(String('z'), Object(a=Array([1]))), ('a', Object(a=Array([2])))])
        operations = Array([Object(op=String('add'), path=String('/a/-'), value=True)])
        result = apply_named(documents, operations)
        self.assertEqual(list(result), ['z', 'a'])
        self.assertEqual(result, {'z': {'a': [1, True]}, 'a': {'a': [2, True]}})
        result['z']['a'].append(9)
        self.assertEqual(documents, {'z': {'a': [1]}, 'a': {'a': [2]}})

    def test_deep_values_without_recursion_limit_changes(self):
        for objects in (False, True):
            source = False
            for _ in range(2000):
                source = {'x': source} if objects else [source]
            documents = {'a': source, 'b': source}
            for operations in ([], [op('replace', '', value=source)]):
                with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as setter:
                    first = apply_named(documents, operations)
                    second = apply_named(documents, operations)
                    setter.assert_not_called()
                nodes = [source, first['a'], first['b'], second['a'], second['b']]
                for _ in range(2000):
                    self.assertEqual(len({id(node) for node in nodes}), 5)
                    nodes = [node['x'] if objects else node[0] for node in nodes]
                for value in nodes:
                    self.assertIs(value, False)


if __name__ == '__main__':
    unittest.main()
