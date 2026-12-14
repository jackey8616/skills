"""Regression tests for the net semantic change flag."""
import copy
import sys
import unittest
from unittest import mock
from jsonpatch import PatchError, apply_with_change_flag


def op(kind, path, **fields):
    return dict(op=kind, path=path, **fields)


class Change(unittest.TestCase):
    def check(self, document, operations, expected, changed):
        result = apply_with_change_flag(document, operations)
        self.assertEqual(result, {'value': expected, 'changed': changed})
        self.assertIs(result['changed'], changed)
        self.assertIs(type(result['value']), type(expected))
        return result

    def test_semantic_noops_and_numeric_equality(self):
        for document in (None, True, False, 1, 2.5, 'x', [], {}):
            result = self.check(document, [], document, False)
            if isinstance(document, (dict, list)):
                self.assertIsNot(result['value'], document)
        self.check(1, [op('replace', '', value=1.0)], 1.0, False)
        self.check({'b': 2, 'a': 1}, [op('replace', '', value={'a': 1, 'b': 2})], {'a': 1, 'b': 2}, False)
        for value in (True, False):
            result = self.check(value, [op('test', '', value=value)], value, False)
            self.assertIs(result['value'], value)
        self.check(None, [op('remove', '')], None, False)
        self.check({'x': [1]}, [op('move', '/x', **{'from': '/x'})], {'x': [1]}, False)

    def test_type_and_array_changes(self):
        for original, replacement in ((True, 1), (False, 0), (0, False), (1, True),
                                       ([1, 2], [2, 1]), ({'x': True}, {'x': 1}),
                                       (None, 'null'), ([], {}), (1.25, 1.75)):
            self.check(original, [op('replace', '', value=replacement)], replacement, True)

    def test_only_net_result_matters(self):
        document = {'a': [0, 1], 'b': 2}
        operations = [op('replace', '/b', value=3), op('replace', '/b', value=2),
                      op('add', '/a/-', value=7), op('remove', '/a/2'),
                      op('copy', '/temp', **{'from': '/a'}), op('remove', '/temp'),
                      op('move', '/c', **{'from': '/b'}), op('move', '/b', **{'from': '/c'}),
                      op('test', '/a', value=[0, 1])]
        before = copy.deepcopy(operations)
        result = self.check(document, operations, {'a': [0, 1], 'b': 2}, False)
        self.assertEqual(document, {'a': [0, 1], 'b': 2})
        self.assertEqual(operations, before)
        result['value']['a'].append(9)
        self.assertEqual(document['a'], [0, 1])

    def test_sequential_successes(self):
        document = {'a': [0, 1, 2]}
        operations = [op('move', '/a/2', **{'from': '/a/0'}), op('copy', '/b', **{'from': '/a'}),
                      op('replace', '/b/0', value=True), op('test', '/b/0', value=True)]
        result = self.check(document, operations, {'a': [1, 2, 0], 'b': [True, 2, 0]}, True)
        self.assertIs(result['value']['b'][0], True)
        self.check({'x': []}, [op('remove', '')], None, True)
        self.check({}, [op('add', '', value=[False])], [False], True)

    def test_shared_inputs_noops_and_calls_are_independent(self):
        shared = []
        document = {'a': shared, 'b': shared}
        value = {'a': shared, 'b': shared}
        operations = [op('replace', '', value=value)]
        first = self.check(document, operations, value, False)
        second = self.check(document, operations, value, False)
        self.assertIsNot(first, second)
        first['value']['a'].append(1)
        self.assertEqual(first['value']['b'], [])
        self.assertEqual(second['value'], {'a': [], 'b': []})
        self.assertEqual(document, {'a': [], 'b': []})
        self.assertEqual(value, {'a': [], 'b': []})
        first['changed'] = True
        self.assertIs(second['changed'], False)

    def test_errors_and_subclasses(self):
        source = {'x': []}
        for bad in (None, {}, op('remove', '/absent'), op('test', '/x', value=False),
                    op('copy', '/z', **{'from': '/absent'}), op('add', '/~2', value=1)):
            operations = [op('add', '/x/-', value=1), bad]
            before = copy.deepcopy(operations)
            with self.assertRaises(PatchError):
                apply_with_change_flag(source, operations)
            self.assertEqual(source, {'x': []})
            self.assertEqual(operations, before)
        for operations in (None, (), {}, 'add'):
            with self.assertRaises(PatchError):
                apply_with_change_flag(source, operations)
        class Object(dict):
            pass
        class Array(list):
            pass
        self.check(Object(a=Array([1])), Array([Object(op='replace', path='/a', value=[1])]), {'a': [1]}, False)

    def test_deep_values_preserve_recursion_limit(self):
        for object_layers in (False, True):
            source, replacement = False, True
            for _ in range(2000):
                source = {'x': source} if object_layers else [source]
                replacement = {'x': replacement} if object_layers else [replacement]
            with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as setter:
                same = apply_with_change_flag(source, [])
                changed = apply_with_change_flag(source, [op('replace', '', value=replacement)])
                setter.assert_not_called()
            self.assertIs(same['changed'], False)
            self.assertIs(changed['changed'], True)
            nodes = [source, replacement, same['value'], changed['value']]
            for _ in range(2000):
                self.assertEqual(len({id(node) for node in nodes}), 4)
                nodes = [node['x'] if object_layers else node[0] for node in nodes]
            self.assertEqual(nodes, [False, True, False, True])
            for node, expected in zip(nodes, (False, True, False, True)):
                self.assertIs(node, expected)


if __name__ == '__main__':
    unittest.main()
