"""Regression tests for independent patch traces."""
import copy
import sys
import unittest
from unittest import mock
from jsonpatch import PatchError, apply_with_trace


def op(kind, path, **fields):
    return dict(op=kind, path=path, **fields)


class Trace(unittest.TestCase):
    def test_every_operation_in_order(self):
        source = {'a': [0, 1, 2]}
        operations = [op('add', '/b', value={'x': 1}), op('replace', '/b/x', value=2),
                      op('copy', '/c', **{'from': '/b'}), op('test', '/c/x', value=2),
                      op('move', '/a/2', **{'from': '/a/0'}), op('remove', '/b')]
        before = copy.deepcopy(operations)
        result = apply_with_trace(source, operations)
        expected = [source, {'a': [0, 1, 2], 'b': {'x': 1}},
                    {'a': [0, 1, 2], 'b': {'x': 2}},
                    {'a': [0, 1, 2], 'b': {'x': 2}, 'c': {'x': 2}},
                    {'a': [0, 1, 2], 'b': {'x': 2}, 'c': {'x': 2}},
                    {'a': [1, 2, 0], 'b': {'x': 2}, 'c': {'x': 2}},
                    {'a': [1, 2, 0], 'c': {'x': 2}}]
        self.assertEqual(result, {'result': expected[-1], 'states': expected})
        self.assertEqual(source, {'a': [0, 1, 2]})
        self.assertEqual(operations, before)
        self.assertIsNot(result['result'], result['states'][-1])

    def test_snapshots_do_not_alias(self):
        shared = []
        source = {'a': shared, 'b': shared}
        value = {'nested': []}
        operations = [op('add', '/c', value=value), op('test', '/c', value={'nested': []})]
        result = apply_with_trace(source, operations)
        containers = []
        todo = [result]
        while todo:
            node = todo.pop()
            if isinstance(node, (list, dict)):
                self.assertNotIn(id(node), containers)
                containers.append(id(node))
                todo.extend(node.values() if isinstance(node, dict) else node)
        for index, state in enumerate(result['states']):
            state['a'].append(index)
            self.assertEqual(state['b'], [])
        result['result']['c']['nested'].append('result')
        self.assertEqual(result['states'][1]['c'], {'nested': []})
        self.assertEqual(result['states'][2]['c'], {'nested': []})
        self.assertEqual(source, {'a': [], 'b': []})
        self.assertEqual(value, {'nested': []})

    def test_empty_trace_and_calls_are_independent(self):
        for source in ({'a': []}, [[], []], None, True, 3.25):
            first = apply_with_trace(source, [])
            second = apply_with_trace(source, [])
            self.assertEqual(first, {'result': source, 'states': [source]})
            self.assertIsNot(first, second)
            self.assertIsNot(first['states'], second['states'])
            if isinstance(source, (dict, list)):
                self.assertIsNot(first['result'], source)
                self.assertIsNot(first['states'][0], source)
                self.assertIsNot(first['result'], first['states'][0])
                self.assertIsNot(first['result'], second['result'])

    def test_root_transitions_and_noops(self):
        operations = [op('replace', '', value=[True]), op('test', '/0', value=True),
                      op('move', '', **{'from': ''}), op('remove', ''),
                      op('add', '', value={'': [False]})]
        result = apply_with_trace({'old': 1}, operations)
        self.assertEqual(result, {'result': {'': [False]},
            'states': [{'old': 1}, [True], [True], [True], None, {'': [False]}]})
        self.assertIs(result['states'][1][0], True)
        self.assertIs(result['result'][''][0], False)
        for state in result['states'][1:4]:
            for other in result['states'][1:4]:
                if state is not other:
                    state.append(None)
                    self.assertEqual(other, [True])
                    state.pop()

    def test_late_failures_leave_inputs_unchanged(self):
        for failing in [op('remove', '/absent'), op('test', '/a', value=[1, 2]),
                        op('add', '/missing/child', value=[]), op('copy', '/z', **{'from': '/absent'})]:
            source = {'a': []}
            nested = source['a']
            value = {'b': []}
            operations = [op('add', '/a/-', value=1), op('add', '/new', value=value), failing]
            before = copy.deepcopy(operations)
            with self.assertRaises(PatchError):
                apply_with_trace(source, operations)
            self.assertEqual(source, {'a': []})
            self.assertIs(source['a'], nested)
            self.assertEqual(value, {'b': []})
            self.assertEqual(operations, before)

    def test_validation_and_subclasses(self):
        for operations in (None, (), {}, 'add', [None], [[]], [{}],
                           [op('unknown', '')], [op('add', '/x')],
                           [op('test', '', value=False)]):
            with self.assertRaises(PatchError):
                apply_with_trace(True, operations)
        class Object(dict):
            pass
        class Array(list):
            pass
        result = apply_with_trace(Object(a=Array([1])), Array([Object(op='replace', path='/a/0', value=2)]))
        self.assertEqual(result, {'result': {'a': [2]}, 'states': [{'a': [1]}, {'a': [2]}]})

    def test_deep_values_keep_recursion_limit(self):
        for object_layers in (False, True):
            source = False
            for _ in range(2000):
                source = {'x': source} if object_layers else [source]
            with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as setter:
                result = apply_with_trace(source, [op('test', '', value=source)])
                setter.assert_not_called()
            current = [source, result['result'], *result['states']]
            for _ in range(2000):
                self.assertEqual(len({id(node) for node in current}), 4)
                current = [node['x'] if object_layers else node[0] for node in current]
            for leaf in current:
                self.assertIs(leaf, False)


if __name__ == '__main__':
    unittest.main()
