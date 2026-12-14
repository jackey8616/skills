"""Independent readiness oracle and direct isolation/validation probes."""
import copy
import itertools
import random
import sys
import unittest
from unittest import mock
from history import HistoryError, build_history


def tx(name, parent='root', operations=None, **extra):
    return dict(id=name, parent=parent, operations=[] if operations is None else operations, **extra)


def op(kind, path, **fields):
    return dict(op=kind, path=path, **fields)


def independent_order(transactions):
    # Enumerate every legal order; choose the lexically smallest whole order.
    parents = {item['id']: item['parent'] for item in transactions}
    orders = []
    for order in itertools.permutations(parents):
        seen = {'root'}
        for name in order:
            if parents[name] not in seen:
                break
            seen.add(name)
        else:
            orders.append(order)
    return list(min(orders)) if orders else None


def identities(value):
    found = []
    todo = [value]
    while todo:
        node = todo.pop()
        if isinstance(node, (dict, list)):
            found.append(id(node))
            todo.extend(node.values() if isinstance(node, dict) else node)
    return found


class Contract(unittest.TestCase):
    def test_canonical_order_matches_exhaustive_oracle(self):
        randomizer = random.Random(51)
        for size in range(1, 7):
            for _ in range(20):
                names = randomizer.sample(['', 'a', 'b', 'A', 'z', 'aa', '~', '雪'], size)
                transactions = [tx(name, randomizer.choice(['root', *names[:i]])) for i, name in enumerate(names)]
                randomizer.shuffle(transactions)
                want = independent_order(transactions)
                result = build_history(None, transactions)
                self.assertEqual(result['order'], want)
                self.assertEqual(list(result['versions']), ['root', *want])
                self.assertEqual(set(result), {'order', 'versions'})
                self.assertTrue(all(value is None for value in result['versions'].values()))
        transactions = [tx('z'), tx('b'), tx('a', 'b'), tx('aa', 'a')]
        self.assertEqual(build_history(0, transactions)['order'], ['b', 'a', 'aa', 'z'])

    def test_forks_use_their_named_parent_and_patch_sequence(self):
        transactions = [
            tx('child', 'left', [op('test', '/x', value=1), op('copy', '/y', **{'from': '/x'})]),
            tx('right', operations=[op('replace', '/x', value=2)]),
            tx('left', operations=[op('replace', '/x', value=1)]),
            tx('later', 'right', [op('add', '/a', value=[0, 1, 2]), op('move', '/a/2', **{'from': '/a/0'}),
                                 op('remove', '/x')])]
        before = copy.deepcopy(transactions)
        result = build_history({'x': 0}, transactions)
        self.assertEqual(result, {'order': ['left', 'child', 'right', 'later'], 'versions': {
            'root': {'x': 0}, 'left': {'x': 1}, 'child': {'x': 1, 'y': 1},
            'right': {'x': 2}, 'later': {'a': [1, 2, 0]}}})
        self.assertEqual(transactions, before)

    def test_every_occurrence_and_call_is_independent(self):
        shared = []
        initial = {'a': shared, 'b': shared}
        value = [shared, shared]
        transactions = [tx('one'), tx('two', 'one'), tx('other', operations=[op('replace', '', value=value)])]
        result = build_history(initial, transactions)
        again = build_history(initial, transactions)
        ids = identities(result)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(set(ids).isdisjoint(identities([initial, transactions, again])))
        result['versions']['root']['a'].append(1)
        result['versions']['one']['b'].append(2)
        result['versions']['other'][0].append(3)
        self.assertEqual(result['versions']['root']['b'], [])
        self.assertEqual(result['versions']['two'], {'a': [], 'b': []})
        self.assertEqual(result['versions']['other'][1], [])
        self.assertEqual(initial, {'a': [], 'b': []})
        self.assertEqual(value, [[], []])

    def test_empty_history_independence(self):
        for initial in ([], {}, {'x': []}, [[], []]):
            transactions = []
            result = build_history(initial, transactions)
            again = build_history(initial, transactions)
            self.assertEqual(result, {'order': [], 'versions': {'root': initial}})
            self.assertIsNot(result['order'], transactions)
            self.assertIsNot(result['order'], again['order'])
            self.assertTrue(set(identities(result)).isdisjoint(identities([initial, again])))

    def test_root_transitions_bool_subclasses_and_ignored_fields(self):
        class Object(dict):
            pass
        class Array(list):
            pass
        transactions = Array([Object(tx('', operations=[op('replace', '', value=[True])], extra=1)),
                              tx('null', '', [op('remove', '')]),
                              tx('bool', 'null', [op('add', '', value=False)])])
        result = build_history(Object(x=1), transactions)
        self.assertEqual(result['order'], ['', 'null', 'bool'])
        self.assertIs(result['versions'][''][0], True)
        self.assertIsNone(result['versions']['null'])
        self.assertIs(result['versions']['bool'], False)
        self.assertIs(build_history(True, [])['versions']['root'], True)
        for initial, operations in [(1, [op('test', '', value=True)]), (False, [op('test', '', value=0)])]:
            with self.assertRaises(HistoryError):
                build_history(initial, [tx('bad', operations=operations)])

    def test_cycles_and_unknown_parents_anywhere(self):
        for transactions in ([tx('x', 'x')], [tx('x', 'y'), tx('y', 'x')],
                             [tx('valid'), tx('x', 'y'), tx('y', 'x')],
                             [tx('valid'), tx('x', 'missing')], [tx('x', 'ROOT')]):
            with self.subTest(transactions=transactions), self.assertRaises(HistoryError):
                build_history({}, transactions)

    def test_malformed_shapes_bounds_and_duplicate_ids(self):
        cases = [None, (), {}, 'x', [None], [[]], [{}],
                 [dict(id='x', operations=[])], [dict(parent='root', operations=[])],
                 [dict(id='x', parent='root')], [tx('root')], [tx('x'), tx('x')], [tx('x'), tx('x', 'x')],
                 [tx(True)], [tx(1)], [tx(None)], [tx('x', True)], [tx('x', None)],
                 [dict(id='x', parent='root', operations=())],
                 [dict(id='x', parent='root', operations=None)],
                 [tx(str(i)) for i in range(41)],
                 [tx('x', operations=[op('test', '', value=None)] * 31)]]
        for transactions in cases:
            with self.subTest(transactions=transactions), self.assertRaises(HistoryError):
                build_history(None, transactions)

    def test_patch_errors_are_normalized_and_atomic(self):
        for bad in (None, {}, op('remove', '/absent'), op('test', '/a', value=False),
                    op('move', '/a'), op('copy', '/z', **{'from': '/absent'})):
            initial = {'a': []}
            value = {'nested': []}
            transactions = [tx('a', operations=[op('add', '/new', value=value)]),
                            tx('z', 'a', [op('add', '/a/-', value=1), bad])]
            before = copy.deepcopy(transactions)
            with self.assertRaises(HistoryError) as caught:
                build_history(initial, transactions)
            self.assertTrue(str(caught.exception))
            self.assertEqual(initial, {'a': []})
            self.assertEqual(value, {'nested': []})
            self.assertEqual(transactions, before)

    def test_full_bounds_and_deep_values(self):
        transactions = [tx(f'v{i:02}', f'v{i-1:02}' if i else 'root',
                           [op('add', '/-', value=j) for j in range(30)]) for i in range(40)]
        result = build_history([], list(reversed(transactions)))
        self.assertEqual(result['order'], [f'v{i:02}' for i in range(40)])
        self.assertEqual(result['versions']['v39'], list(range(30)) * 40)
        for object_layers in (False, True):
            initial = False
            for _ in range(2000):
                initial = {'x': initial} if object_layers else [initial]
            with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as setter:
                result = build_history(initial, [tx('x'), tx('y', 'x')])
                setter.assert_not_called()
            current = [initial, *result['versions'].values()]
            for _ in range(2000):
                self.assertEqual(len({id(node) for node in current}), 4)
                current = [node['x'] if object_layers else node[0] for node in current]
            self.assertTrue(all(node is False for node in current))


if __name__ == '__main__':
    unittest.main()
