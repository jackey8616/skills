"""Independent bounded enumeration plus explicit residual-flow contract probes."""
import copy
import itertools
import random
import unittest
from flow import FlowError, minimum_flow


def edge(name, source, target, lower=0, upper=2, cost=0):
    return dict(id=name, source=source, target=target, lower=lower, upper=upper, cost=cost)


def oracle(nodes, edges, balances):
    edges = sorted(edges, key=lambda e: e['id'])
    best = None
    for flows in itertools.product(*(range(e['lower'], e['upper'] + 1) for e in edges)):
        net = {node: 0 for node in nodes}
        for e, amount in zip(edges, flows):
            net[e['source']] += amount
            net[e['target']] -= amount
        if any(net[node] != balances.get(node, 0) for node in nodes):
            continue
        cost = sum(amount * e['cost'] for e, amount in zip(edges, flows))
        score = cost, flows
        if best is None or score < best:
            best = score
    if best is None:
        return None
    cost, flows = best
    return {'flows': [(e['id'], amount) for e, amount in zip(edges, flows)], 'cost': cost}


class Contract(unittest.TestCase):
    def check_case(self, nodes, edges, balances, expected='oracle'):
        before = copy.deepcopy((nodes, edges, balances))
        if expected == 'oracle':
            expected = oracle(nodes, edges, balances)
        result = minimum_flow(nodes, edges, balances)
        self.assertEqual(result, expected)
        self.assertEqual((nodes, edges, balances), before)
        if result is not None:
            self.assertEqual(set(result), {'flows', 'cost'})
            self.assertIs(type(result['cost']), int)
            self.assertIsInstance(result['flows'], list)
            self.assertTrue(all(isinstance(row, tuple) and type(row[1]) is int for row in result['flows']))
            again = minimum_flow(nodes, edges, balances)
            self.assertIsNot(result, again)
            self.assertIsNot(result['flows'], again['flows'])
            for original in (nodes, edges):
                self.assertIsNot(result['flows'], original)
            result['flows'].append(('changed', 0))
            result['cost'] = 999
            self.assertEqual(again, expected)
            self.assertEqual((nodes, edges, balances), before)

    def test_tiny_independent_enumeration(self):
        rng = random.Random(33017)
        nodes = ['z', '', 'a']
        for iteration in range(240):
            edges = []
            balances = dict.fromkeys(nodes, 0)
            for i in range(rng.randrange(1, 6)):
                source, target = rng.choice(nodes), rng.choice(nodes)
                lower = rng.randrange(2)
                upper = rng.randrange(lower, 3)
                amount = rng.randrange(lower, upper + 1)
                edges.append(edge(f'e{i}', source, target, lower, upper, rng.randrange(-4, 5)))
                balances[source] += amount
                balances[target] -= amount
            if iteration % 3 == 0:
                balances[nodes[0]] += 2
                balances[nodes[1]] -= 2
            rng.shuffle(edges)
            with self.subTest(edges=edges, balances=balances):
                self.check_case(nodes, edges, balances)

    def test_lower_bounds_and_infeasibility(self):
        self.check_case(['a', 'b'], [edge('x', 'a', 'b', 1, 2, 3), edge('y', 'b', 'a', 0, 2, 4)], {},
                        {'flows': [('x', 1), ('y', 1)], 'cost': 7})
        self.check_case(['a', 'b'], [edge('x', 'a', 'b', 1, 2, 3)], {}, None)
        self.check_case(['a', 'b'], [edge('x', 'a', 'b', 0, 2, 1)], {'a': 3, 'b': -3}, None)
        self.check_case(['a', 'b', 'isolated'], [edge('x', 'a', 'b', 0, 20, 0)], {'a': 1, 'isolated': -1}, None)
        self.check_case(['a', 'b'], [], {'a': 1, 'b': -1}, None)
        self.check_case(['a', 'b'], [edge('x', 'a', 'b', 20, 20, -3)], {'a': 20, 'b': -20},
                        {'flows': [('x', 20)], 'cost': -60})

    def test_negative_circulations_and_self_loops(self):
        self.check_case(['a', 'b'], [edge('x', 'a', 'b', 0, 2, -5), edge('y', 'b', 'a', 0, 1, 2)], {},
                        {'flows': [('x', 1), ('y', 1)], 'cost': -3})
        self.check_case(['a'], [edge('negative', 'a', 'a', 1, 4, -3), edge('positive', 'a', 'a', 2, 5, 7), edge('zero', 'a', 'a', 1, 5, 0)], {},
                        {'flows': [('negative', 4), ('positive', 2), ('zero', 1)], 'cost': 2})
        self.check_case(['a', 'b', 'c'], [edge('ab', 'a', 'b', 0, 3, -4), edge('bc', 'b', 'c', 0, 2, 1), edge('ca', 'c', 'a', 0, 2, 1)], {'a': 1, 'b': -1},
                        {'flows': [('ab', 3), ('bc', 2), ('ca', 2)], 'cost': -8})

    def test_parallel_edges_and_global_lexical_ties(self):
        self.check_case(['b', 'a'], [edge('b', 'a', 'b', 0, 2, 3), edge('a', 'a', 'b', 0, 2, 3)], {'a': 2, 'b': -2},
                        {'flows': [('a', 0), ('b', 2)], 'cost': 6})
        self.check_case(['s', 'x', 'y', 't'], [edge('a', 's', 'x', 0, 1, 0), edge('b', 'x', 't', 0, 1, 2), edge('c', 's', 'y', 0, 1, 1), edge('d', 'y', 't', 0, 1, 1)], {'s': 1, 't': -1},
                        {'flows': [('a', 0), ('b', 0), ('c', 1), ('d', 1)], 'cost': 2})
        self.check_case(['', 'b'], [edge('', '', 'b', 0, 2, 1)], {'': 1, 'b': -1}, {'flows': [('', 1)], 'cost': 1})

    def test_exact_large_cost_choices(self):
        for huge in (2**60, 10**1000):
            self.check_case(['s', 't'], [edge('a', 's', 't', 0, 1, huge), edge('b', 's', 't', 0, 1, huge + 1)], {'s': 1, 't': -1},
                            {'flows': [('a', 1), ('b', 0)], 'cost': huge})
            self.check_case(['s', 't'], [edge('a', 's', 't', 0, 1, -huge), edge('b', 's', 't', 0, 1, -huge + 1)], {'s': 1, 't': -1},
                            {'flows': [('a', 1), ('b', 0)], 'cost': -huge})

    def test_empty_and_zero_edges(self):
        self.check_case([], [], {})
        self.check_case(['a'], [], {'a': 0})
        self.check_case(['a'], [edge('fixed', 'a', 'a', 0, 0, -9)], {})
        self.check_case(['a'], [dict(edge('x', 'a', 'a'), ignored=[])], {})

    def test_validation_preserves_inputs(self):
        good = edge('x', 'a', 'b', 0, 1, 2)
        cases = [(None, [], {}), ((), [], {}), ([1], [], {}), (['a', 'a'], [], {}),
                 ([], None, {}), ([], (), {}), ([], [], []),
                 (['a'], [], {'a': True}), (['a'], [], {'a': 0.0}), (['a'], [], {'unknown': 0}),
                 (['a'], [], {'a': 1}), (['a', 'b'], [None], {}), (['a', 'b'], [good, dict(good, cost=99)], {}),
                 ([str(i) for i in range(31)], [], {}),
                 (['a'], [edge(str(i), 'a', 'a', 0, 0, 0) for i in range(81)], {})]
        for field in good:
            missing = dict(good)
            del missing[field]
            cases.append((['a', 'b'], [missing], {}))
        for field, value in [('id', []), ('source', []), ('target', []), ('source', 'unknown'), ('target', 'unknown'),
                             ('lower', True), ('upper', False), ('cost', True), ('cost', 1.0), ('cost', None),
                             ('lower', -1), ('lower', 2), ('upper', 21), ('upper', 1.5)]:
            cases.append((['a', 'b'], [dict(good, **{field: value})], {}))
        for args in cases:
            before = copy.deepcopy(args)
            with self.subTest(args=args), self.assertRaises(FlowError):
                minimum_flow(*args)
            self.assertEqual(args, before)

    def test_full_bounds(self):
        nodes = [f'n{i:02d}' for i in range(30)]
        edges = [edge(f'chain{i:02d}', nodes[i], nodes[i + 1], 0, 20, 1) for i in range(29)]
        expected = [(f'chain{i:02d}', 20) for i in range(29)]
        cost = 580
        for i in range(51):
            unit = (-1, 0, 1)[i % 3]
            edges.append(edge(f'loop{i:02d}', nodes[i % 30], nodes[i % 30], 3, 20, unit))
            amount = 20 if unit < 0 else 3
            expected.append((f'loop{i:02d}', amount))
            cost += amount * unit
        self.check_case(nodes[::-1], edges[::-1], {nodes[0]: 20, nodes[-1]: -20}, {'flows': expected, 'cost': cost})


if __name__ == '__main__':
    unittest.main()
