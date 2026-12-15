"""Independent dependency-order enumeration and explicit merge expectations."""
import copy
import itertools
import random
import sys
import unittest
from unittest import mock
from history import HistoryError, build_merged_history


def patch(name, parent='root', operations=None, **extra):
    return dict(id=name, parent=parent, operations=[] if operations is None else operations, **extra)


def merge(name, base='root', left='root', right='root', operations=None):
    return dict(id=name, base=base, left=left, right=right,
                operations=[] if operations is None else operations)


def op(kind, path, **fields):
    return dict(op=kind, path=path, **fields)


def snap(value):
    return {'present': True, 'value': value}


def conflict(path, base, left, right):
    return dict(path=path, base=snap(base), left=snap(left), right=snap(right))


def container_ids(value):
    result = []
    pending = [value]
    while pending:
        value = pending.pop()
        if isinstance(value, (dict, list)):
            result.append(id(value))
            pending.extend(value.values() if isinstance(value, dict) else value)
    return result


def order_oracle(transactions):
    dependencies = {tx['id']: {tx['parent']} if 'parent' in tx else {tx[k] for k in ('base', 'left', 'right')}
                    for tx in transactions}
    valid = []
    for order in itertools.permutations(dependencies):
        done = {'root'}
        for name in order:
            if not dependencies[name] <= done:
                break
            done.add(name)
        else:
            valid.append(order)
    return list(min(valid))


class Contract(unittest.TestCase):
    def test_readiness_order_with_repeated_dependencies(self):
        randomizer = random.Random(38)
        for size in range(1, 7):
            for _ in range(12):
                names = randomizer.sample(['', 'A', 'a', 'b', 'aa', 'z', '雪'], size)
                transactions = []
                for i, name in enumerate(names):
                    available = ['root', *names[:i]]
                    transactions.append(merge(name, *(randomizer.choice(available) for _ in range(3)))
                                        if i % 2 else patch(name, randomizer.choice(available)))
                randomizer.shuffle(transactions)
                result = build_merged_history(None, transactions)
                want = order_oracle(transactions)
                self.assertEqual(result['order'], want)
                self.assertEqual(list(result['versions']), ['root', *want])
                self.assertEqual(list(result['conflicts']), ['root', *want])
                self.assertTrue(all(value is None for value in result['versions'].values()))
                self.assertTrue(all(value == [] for value in result['conflicts'].values()))
        transactions = [patch('z'), merge('a', 'b', 'b', 'b'), patch('b'), patch('aa', 'a')]
        self.assertEqual(build_merged_history(1, transactions)['order'], ['b', 'a', 'aa', 'z'])

    def test_conflict_roles_and_post_merge_patches(self):
        transactions = [merge('m', 'root', 'l', 'r', [op('test', '/x', value=0), op('replace', '/x', value=9),
                                                   op('copy', '/y', **{'from': '/x'})]),
                        patch('r', operations=[op('replace', '/x', value=2)]),
                        patch('l', operations=[op('replace', '/x', value=1)]),
                        patch('child', 'm', [op('remove', '/x')])]
        before = copy.deepcopy(transactions)
        result = build_merged_history({'x': 0}, transactions)
        self.assertEqual(result, {'order': ['l', 'r', 'm', 'child'],
            'versions': {'root': {'x': 0}, 'l': {'x': 1}, 'r': {'x': 2}, 'm': {'x': 9, 'y': 9}, 'child': {'y': 9}},
            'conflicts': {'root': [], 'l': [], 'r': [], 'm': [conflict('/x', 0, 1, 2)], 'child': []}})
        self.assertEqual(transactions, before)
        swapped = [dict(t, left='r', right='l') if t['id']=='m' else t for t in transactions]
        self.assertEqual(build_merged_history({'x': 0}, swapped)['conflicts']['m'], [conflict('/x', 0, 2, 1)])

    def test_conflict_snapshots_and_decoded_path_order(self):
        left = {'a/': [1], 'a0': [2], 'x': {'one': 1}}
        right = {'a/': [3], 'a0': [4], 'x': {'one': 2}}
        transactions = [patch('l', operations=[op('replace', '', value=left)]),
                        patch('r', operations=[op('replace', '', value=right)]),
                        merge('m', 'root', 'l', 'r'), merge('n', 'root', 'l', 'r')]
        initial = {'a/': [0], 'a0': [0], 'x': {'one': 0}}
        result = build_merged_history(initial, transactions)
        want = [dict(path='/a~1', base=snap([0]), left=snap([1]), right=snap([3])),
                dict(path='/a0', base=snap([0]), left=snap([2]), right=snap([4])),
                dict(path='/x/one', base=snap(0), left=snap(1), right=snap(2))]
        self.assertEqual(result['conflicts']['m'], want)
        self.assertEqual(result['versions']['m'], initial)
        all_ids = container_ids(result)
        self.assertEqual(len(all_ids), len(set(all_ids)))
        self.assertTrue(set(all_ids).isdisjoint(container_ids([initial, transactions])))
        result['conflicts']['m'][0]['base']['value'].append(9)
        result['conflicts']['m'][0]['left']['value'].append(8)
        self.assertEqual(result['conflicts']['n'], want)
        self.assertEqual(result['conflicts']['m'][1]['base'], snap([0]))
        self.assertEqual(left['a/'], [1])

    def test_absent_roles_and_independence_between_calls(self):
        cases = [({}, {'x': 1}, {'x': 2}, 'base'),
                 ({'x': 0}, {}, {'x': 1}, 'left'),
                 ({'x': 0}, {'x': 1}, {}, 'right')]
        for initial, left, right, absent_role in cases:
            with self.subTest(role=absent_role):
                transactions = [patch('l', operations=[op('replace', '', value=left)]),
                                patch('r', operations=[op('replace', '', value=right)]),
                                merge('m', 'root', 'l', 'r')]
                first = build_merged_history(initial, transactions)
                second = build_merged_history(initial, transactions)
                expected = dict(path='/x')
                for role, value in zip(('base', 'left', 'right'), (initial, left, right)):
                    expected[role] = snap(value['x']) if 'x' in value else {'present': False}
                self.assertEqual(first['conflicts']['m'], [expected])
                for role in ('base', 'left', 'right'):
                    self.assertIs(first['conflicts']['m'][0][role]['present'], role != absent_role)
                self.assertEqual(second, first)
                all_ids = container_ids(first) + container_ids(second)
                self.assertEqual(len(all_ids), len(set(all_ids)))
                self.assertTrue(set(all_ids).isdisjoint(container_ids([initial, transactions])))
                first['conflicts']['m'][0][absent_role]['present'] = True
                self.assertEqual(second['conflicts']['m'][0][absent_role], {'present': False})
        transactions = [patch('l', operations=[op('replace', '', value={'x': 1, 'y': None})]),
                        patch('r', operations=[op('replace', '', value={'x': 2, 'y': 3})]),
                        merge('m', 'root', 'l', 'r')]
        conflicts = build_merged_history({}, transactions)['conflicts']['m']
        self.assertEqual(conflicts, [dict(path='/x', base={'present': False}, left=snap(1), right=snap(2)),
                                     dict(path='/y', base={'present': False}, left=snap(None), right=snap(3))])
        ids = container_ids(conflicts)
        self.assertEqual(len(ids), len(set(ids)))

    def test_empty_conflict_lists_and_call_independence(self):
        for transactions in ([], [patch('a'), patch('b', 'a'), merge('c', 'a', 'a', 'a')]):
            initial = {'x': []}
            result = build_merged_history(initial, transactions)
            again = build_merged_history(initial, transactions)
            self.assertEqual(set(result), {'order', 'versions', 'conflicts'})
            ids = container_ids(result)
            self.assertEqual(len(ids), len(set(ids)))
            self.assertTrue(set(ids).isdisjoint(container_ids([initial, transactions, again])))
            result['conflicts']['root'].append({'caller': []})
            for name in result['order']:
                self.assertEqual(result['conflicts'][name], [])
            self.assertEqual(again['conflicts']['root'], [])
            self.assertEqual(initial, {'x': []})

    def test_shared_values_bool_kinds_and_root_transitions(self):
        shared = []
        initial = [shared, shared]
        value = [shared, shared]
        result = build_merged_history(initial, [patch('a', operations=[op('replace', '', value=value)]),
                                               merge('b', 'root', 'a', 'a')])
        ids = container_ids(result)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(set(ids).isdisjoint(container_ids([initial, value])))
        for initial, left, right, expected in ((True, 1, True, 1), (True, False, True, False),
                                                (False, 0, True, False)):
            result = build_merged_history(initial, [patch('l', operations=[op('replace', '', value=left)]),
                                                    patch('r', operations=[op('replace', '', value=right)]),
                                                    merge('m', 'root', 'l', 'r')])
            self.assertIs(type(result['versions']['m']), type(expected))
            self.assertEqual(result['versions']['m'], expected)
        result = build_merged_history({'x': 1}, [merge('', operations=[op('remove', '')]),
                                                patch('next', '', [op('add', '', value=[True])])])
        self.assertEqual(result['versions']['next'], [True])
        self.assertIs(result['versions']['next'][0], True)

    def test_errors_and_atomicity(self):
        cases = [None, (), {}, [None], [{}], [patch('root')], [patch('a'), patch('a')],
                 [patch('a', None)], [patch(True)], [merge('a', left=False)],
                 [dict(id='a', operations=[], base='root', left='root')],
                 [dict(patch('a'), left='root')], [patch('a', 'unknown')], [merge('a', base='unknown')],
                 [patch('a', 'a')], [merge('a', left='b'), merge('b', base='a')],
                 [patch('ok'), merge('a', right='b'), patch('b', 'a')],
                 [dict(id='a', parent='root')], [dict(id='a', parent='root', operations=())],
                 [patch(str(i)) for i in range(41)], [patch('a', operations=[op('test','',value={})]*31)]]
        for transactions in cases:
            with self.subTest(transactions=transactions), self.assertRaises(HistoryError):
                build_merged_history({}, transactions)
        for bad in (None, {}, op('remove', '/missing'), op('test', '/x', value=False)):
            initial = {'x': []}
            value = {'a': []}
            transactions = [patch('a', operations=[op('add', '/new', value=value)]),
                            merge('z', 'root', 'a', 'a', [op('add', '/x/-', value=1), bad])]
            before = copy.deepcopy(transactions)
            with self.assertRaises(HistoryError) as caught:
                build_merged_history(initial, transactions)
            self.assertTrue(str(caught.exception))
            self.assertEqual(initial, {'x': []})
            self.assertEqual(value, {'a': []})
            self.assertEqual(transactions, before)

    def test_full_bounds_subclasses_and_deep_merge(self):
        class Object(dict):
            pass
        class Array(list):
            pass
        transactions = Array(Object(merge(f'v{i:02}', *([f'v{i-1:02}' if i else 'root']*3),
                                    operations=[op('add', '/-', value=j) for j in range(30)])) for i in range(40))
        result = build_merged_history(Array([]), list(reversed(transactions)))
        self.assertEqual(result['versions']['v39'], list(range(30))*40)
        self.assertEqual(result['order'], [f'v{i:02}' for i in range(40)])
        initial, left, right = 0, 1, 2
        for _ in range(2000):
            initial, left, right = {'x': initial}, {'x': left}, {'x': right}
        transactions = [patch('l', operations=[op('replace', '', value=left)]),
                        patch('r', operations=[op('replace', '', value=right)]), merge('m', 'root', 'l', 'r')]
        with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as setter:
            result = build_merged_history(initial, transactions)
            setter.assert_not_called()
        self.assertEqual(result['conflicts']['m'], [conflict('/x'*2000, 0, 1, 2)])
        nodes = [initial, result['versions']['root'], result['versions']['m']]
        for _ in range(2000):
            self.assertEqual(len({id(node) for node in nodes}), 3)
            nodes = [node['x'] for node in nodes]
        self.assertEqual(nodes, [0,0,0])


if __name__ == '__main__':
    unittest.main()
