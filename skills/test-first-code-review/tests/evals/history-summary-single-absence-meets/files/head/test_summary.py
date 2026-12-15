import copy
import sys
import unittest
from unittest import mock
from history import HistoryError, history_summary


def op(kind, path, **fields):
    return dict(op=kind, path=path, **fields)


def patch(name, parent='root', operations=None):
    return dict(id=name, parent=parent, operations=[] if operations is None else operations)


def merge(name, operations=None):
    return dict(id=name, base='root', left='l', right='r',
                operations=[] if operations is None else operations)


def row(name, objects=0, arrays=0, scalars=0, depth=0, conflicts=0):
    return dict(id=name, objects=objects, arrays=arrays, scalars=scalars,
                max_depth=depth, conflicts=conflicts)


class Summary(unittest.TestCase):
    def test_canonical_readiness_and_version_values(self):
        transactions = [patch('z', operations=[op('replace', '', value=[1, 2])]),
                        patch('a', 'b', [op('replace', '', value={})]),
                        patch('b', operations=[op('replace', '', value=False)])]
        before = copy.deepcopy(transactions)
        self.assertEqual(history_summary(None, transactions),
                         [row('root', scalars=1), row('b', scalars=1),
                          row('a', objects=1), row('z', arrays=1, scalars=2, depth=1)])
        self.assertEqual(transactions, before)

    def test_nested_occurrences_and_empty_containers(self):
        initial = {'x': [True, None, {'a': 'text'}], 'y': {}}
        before = copy.deepcopy(initial)
        self.assertEqual(history_summary(initial, []),
                         [row('root', objects=3, arrays=1, scalars=3, depth=3)])
        self.assertEqual(initial, before)
        for initial, expected in [([], row('root', arrays=1)), ({}, row('root', objects=1)),
                                  (False, row('root', scalars=1)), (None, row('root', scalars=1))]:
            actual = history_summary(initial, [])
            self.assertEqual(actual, [expected])
            for key in ('objects', 'arrays', 'scalars', 'max_depth', 'conflicts'):
                self.assertIs(type(actual[0][key]), int)

    def test_conflicts_precede_local_patch_and_do_not_inherit(self):
        transactions = [merge('m', [op('remove', '/x')]),
                        patch('r', operations=[op('replace', '/x', value=2)]),
                        patch('l', operations=[op('replace', '/x', value=1)]),
                        patch('child', 'm')]
        self.assertEqual(history_summary({'x': 0}, transactions),
                         [row('root', objects=1, scalars=1, depth=1),
                          row('l', objects=1, scalars=1, depth=1),
                          row('r', objects=1, scalars=1, depth=1),
                          row('m', objects=1, conflicts=1), row('child', objects=1)])

    def test_shared_occurrences_are_counted_separately(self):
        shared = []
        initial = [shared, shared]
        transactions = [patch('a', operations=[op('replace', '', value={'x': shared, 'y': shared})])]
        self.assertEqual(history_summary(initial, transactions),
                         [row('root', arrays=3, depth=1), row('a', objects=1, arrays=2, depth=1)])
        self.assertEqual(initial, [[], []])
        self.assertIs(initial[0], shared)
        self.assertIs(initial[1], shared)
        self.assertEqual(transactions[0]['operations'][0]['value'], {'x': [], 'y': []})

    def test_records_lists_and_calls_are_independent(self):
        for transactions in ([], [patch('a'), patch('b', 'a')]):
            first = history_summary(None, transactions)
            second = history_summary(None, transactions)
            self.assertEqual(first, second)
            self.assertIsNot(first, second)
            self.assertEqual(len({id(item) for item in first + second}), len(first) + len(second))
            first[0]['scalars'] = 99
            first.append({'caller': []})
            self.assertEqual(second, [row(name, scalars=1) for name in ['root', *[t['id'] for t in transactions]]])
            self.assertEqual(len(transactions), len(second) - 1)

    def test_errors_leave_inputs_unchanged(self):
        for transactions in (None, (), [patch('a', 'missing')], [patch('a'), patch('a')],
                             [patch('a', 'b'), patch('b', 'a')]):
            with self.subTest(transactions=transactions), self.assertRaises(HistoryError):
                history_summary({}, transactions)
        initial = {'x': []}
        value = {'nested': []}
        transactions = [patch('a', operations=[op('add', '/new', value=value)]),
                        patch('b', 'a', [op('add', '/x/-', value=1), op('remove', '/missing')])]
        before = copy.deepcopy(transactions)
        with self.assertRaises(HistoryError):
            history_summary(initial, transactions)
        self.assertEqual(initial, {'x': []})
        self.assertEqual(value, {'nested': []})
        self.assertEqual(transactions, before)

    def test_deep_values_and_full_transaction_bounds(self):
        initial = True
        for _ in range(2000):
            initial = [initial]
        transactions = [patch(f'v{i:02}', f'v{i-1:02}' if i else 'root') for i in range(40)]
        with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as setter:
            result = history_summary(initial, list(reversed(transactions)))
            setter.assert_not_called()
        self.assertEqual(result, [row(name, arrays=2000, scalars=1, depth=2000)
                                  for name in ['root', *[f'v{i:02}' for i in range(40)]]])
        for _ in range(2000):
            self.assertEqual(len(initial), 1)
            initial = initial[0]
        self.assertIs(initial, True)

    def test_ordinary_subclasses_and_empty_version_name(self):
        class Object(dict):
            pass
        class Array(list):
            pass
        class Text(str):
            pass
        initial = Object(x=Array([Text('value')]))
        transactions = Array([Object(id=Text(''), parent=Text('root'), operations=Array([]))])
        self.assertEqual(history_summary(initial, transactions),
                         [row('root', objects=1, arrays=1, scalars=1, depth=2),
                          row('', objects=1, arrays=1, scalars=1, depth=2)])

    def test_multiple_absent_conflicts_and_successful_full_patches(self):
        transactions = [merge('m', [op('add', '/z', value=[])]),
                        patch('l', operations=[op('replace', '', value={'a':1,'b':2})]),
                        patch('r', operations=[op('replace', '', value={'a':3,'b':4})]),
                        patch('child', 'm', [op('add','/z/-',value=True),
                                            op('add','/z/-',value=False),op('remove','/z/0')])]
        result = history_summary({}, transactions)
        self.assertEqual(result, [row('root',objects=1),
            row('l',objects=1,scalars=2,depth=1),row('r',objects=1,scalars=2,depth=1),
            row('m',objects=1,arrays=1,depth=1,conflicts=2),
            row('child',objects=1,arrays=1,scalars=1,depth=2)])
        for record in result:
            for key in ('objects','arrays','scalars','max_depth','conflicts'):
                self.assertIs(type(record[key]),int)
        transactions = [patch(f'v{i:02}', f'v{i-1:02}' if i else 'root',
                              [op('add','/-',value=j) for j in range(30)]) for i in range(40)]
        self.assertEqual(history_summary([], list(reversed(transactions))),
                         [row('root',arrays=1)] + [row(f'v{i:02}',arrays=1,scalars=30*(i+1),depth=1) for i in range(40)])


if __name__ == '__main__':
    unittest.main()
