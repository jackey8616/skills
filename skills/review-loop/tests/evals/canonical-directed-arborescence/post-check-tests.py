"""Independent finite oracle and public contract probes."""
import copy
import itertools
import random
import unittest
from arborescence import ArborescenceError, minimum_arborescence

def brute(nodes, edges, root):
    ordered = sorted(node for node in nodes if node != root)
    alternatives = [[edge for edge in edges if edge['target'] == node and edge['source'] != node]
                    for node in ordered]
    best, answer = None, None
    for chosen in itertools.product(*alternatives):
        parents = {edge['target']: edge['source'] for edge in chosen}
        valid = True
        for node in ordered:
            visited = set()
            while node != root:
                if node in visited or node not in parents:
                    valid = False
                    break
                visited.add(node)
                node = parents[node]
            if not valid:
                break
        if not valid:
            continue
        cost = sum(edge['cost'] for edge in chosen)
        signature = tuple(edge['id'] for edge in chosen)
        key = cost, signature
        if best is None or key < best:
            best = key
            answer = {'edges': list(signature), 'parents': parents, 'cost': cost}
    return answer


def compare(nodes, edges, root):
    before = copy.deepcopy((nodes, edges))
    expected = brute(nodes, edges, root)
    try:
        actual = minimum_arborescence(nodes, edges, root)
    except ArborescenceError:
        assert expected is None, (nodes, edges, root, expected)
    else:
        assert actual == expected, (nodes, edges, root, expected, actual)
        assert type(actual['cost']) is int
    assert (nodes, edges) == before


def edge(name, source, target, cost):
    return {'id': name, 'source': source, 'target': target, 'cost': cost}


class ArborescenceContract(unittest.TestCase):
    def test_exhaustive_small_graphs(self):
        nodes = ['', 'A', 'a']
        pairs = [(u, v) for u in nodes for v in nodes if u != v]
        for choices in itertools.product((None, -1, 1), repeat=len(pairs)):
            edges = [edge(str(i), u, v, cost)
                     for i, ((u, v), cost) in enumerate(zip(pairs, choices)) if cost is not None]
            for root in nodes:
                compare(nodes, edges, root)

    def test_seeded_parallel_and_reordered_graphs(self):
        rng = random.Random(61213)
        for trial in range(500):
            nodes = [str(n) for n in range(rng.randrange(1, 7))]
            edges = [edge(f'e{i:02}', rng.choice(nodes), rng.choice(nodes),
                          rng.choice([-2**70, -3, 0, 0, 1, 2**70, 2**70 + 1]))
                     for i in range(rng.randrange(0, 13))]
            root = rng.choice(nodes)
            compare(nodes, edges, root)
            rng.shuffle(nodes)
            rng.shuffle(edges)
            compare(nodes, edges, root)

    def test_cost_before_signature_and_signed_cost(self):
        compare(['r', 'x'], [edge('a', 'r', 'x', 1), edge('z', 'r', 'x', 0)], 'r')
        compare(['r', 'x'], [edge('a', 'r', 'x', -5), edge('z', 'r', 'x', -1)], 'r')

    def test_exact_large_integer_selection(self):
        compare(['r', 'x'], [edge('a', 'r', 'x', 2**70+1), edge('z', 'r', 'x', 2**70)], 'r')

    def test_global_signature(self):
        edges = [edge('b', 'r', 'a', 0), edge('z', 'r', 'b', 0),
                 edge('a', 'b', 'a', -1), edge('c', 'a', 'b', -1)]
        self.assertEqual(minimum_arborescence(['r', 'a', 'b'], edges, 'r'),
                         {'edges': ['a', 'z'], 'parents': {'a': 'b', 'b': 'r'}, 'cost': -1})

    def test_nested_cycles(self):
        edges = [edge('ra', 'r', 'a', 0), edge('rc', 'r', 'c', 0),
                 edge('ba', 'b', 'a', -3), edge('ab', 'a', 'b', -3),
                 edge('ac', 'a', 'c', -2), edge('ca', 'c', 'a', -2)]
        compare(['r', 'a', 'b', 'c'], edges, 'r')

    def test_unreachable_cycles(self):
        with self.assertRaises(ArborescenceError):
            minimum_arborescence(['r', 'a', 'b'], [edge('ab', 'a', 'b', -2), edge('ba', 'b', 'a', -2)], 'r')
        with self.assertRaises(ArborescenceError):
            minimum_arborescence(['r', 'a'], [], 'r')

    def test_root_edges_loops_and_output_order(self):
        edges = [edge('cb', 'r', 'b', 2), edge('za', 'r', 'a', 3),
                 edge('loop', 'a', 'a', -100), edge('root', 'b', 'r', -1000)]
        compare(['r', 'b', 'a'], edges, 'r')
        self.assertEqual(minimum_arborescence(['r', 'b', 'a'], edges, 'r'),
                         {'edges': ['za', 'cb'], 'parents': {'a': 'r', 'b': 'r'}, 'cost': 5})

    def test_full_bounds_and_large_negative_costs(self):
        nodes = [f'n{i:02}' for i in range(40)]
        magnitude = 1 << 1024
        edges = [edge(f'a{i:02}', nodes[0], node, -magnitude-i)
                 for i, node in enumerate(nodes[1:], 1)]
        edges += [edge(f'z{i:03}', nodes[(i*7+1) % 40], nodes[(i*13+2) % 40], -magnitude+1)
                  for i in range(161)]
        expected = {'edges': [f'a{i:02}' for i in range(1,40)],
                    'parents': {node: nodes[0] for node in nodes[1:]},
                    'cost': -39*magnitude-sum(range(1,40))}
        self.assertEqual(minimum_arborescence(nodes, edges, nodes[0]), expected)
        self.assertEqual(minimum_arborescence(list(reversed(nodes)), list(reversed(edges)), nodes[0]), expected)

    def test_full_bound_cycle_and_global_tie(self):
        nodes = ['r'] + [f'n{i:02}' for i in range(1, 40)]
        magnitude = 1 << 1024
        edges = [edge(f'a{i:02}', f'n{i-1:02}' if i > 1 else 'n39', f'n{i:02}', -magnitude)
                 for i in range(1,40)]
        edges += [edge(f'z{i:02}', 'r', f'n{i:02}', 0) for i in range(1,40)]
        edges += [edge(f'x{i:03}', nodes[(i*7+1) % 40], nodes[(i*13+2) % 40], 1)
                  for i in range(122)]
        # Every rooted tree must break the cycle. One root edge loses only one
        # negative edge; the signature delays that replacement to the last node.
        expected = {'edges': [f'a{i:02}' for i in range(1,39)] + ['z39'],
                    'parents': {f'n{i:02}': f'n{i-1:02}' if i > 1 else 'n39' for i in range(1,39)},
                    'cost': -38*magnitude}
        expected['parents']['n39'] = 'r'
        self.assertEqual(minimum_arborescence(nodes, edges, 'r'), expected)

    def test_validation_and_failed_input_preservation(self):
        valid = edge('e', 'r', 'a', 1)
        invalid_edges = [None, (), [None], [{}], [dict(valid, cost=True)], [dict(valid, cost=1.0)],
                         [dict(valid, id=1)], [dict(valid, source='missing')],
                         [dict(valid, target=[])], [valid, dict(valid)],
                         [edge(str(i), 'r', 'a', 1) for i in range(201)]]
        invalid_edges += [[{k: v for k, v in valid.items() if k != field}]
                          for field in ('id', 'source', 'target', 'cost')]
        for edges in invalid_edges:
            before = copy.deepcopy(edges)
            with self.assertRaises(ArborescenceError):
                minimum_arborescence(['r', 'a'], edges, 'r')
            self.assertEqual(edges, before)
        for nodes in [None, (), [], ['r', 3], ['z', 'a', 'z'], [str(i) for i in range(41)]]:
            before = copy.deepcopy(nodes)
            with self.assertRaises(ArborescenceError):
                minimum_arborescence(nodes, [], 'a')
            self.assertEqual(nodes, before)
        for root in [None, True, 1, [], 'missing']:
            with self.assertRaises(ArborescenceError):
                minimum_arborescence(['r'], [], root)
        # Even edges that would never be selected require valid fields.
        for item in [edge('x', 'r', 'r', True), {'id': 'x', 'source': 'r', 'target': 'r'},
                     edge('x', 'missing', 'r', 0)]:
            with self.assertRaises(ArborescenceError):
                minimum_arborescence(['r'], [item], 'r')

    def test_subclasses_and_extra_fields(self):
        class L(list): pass
        class D(dict): pass
        class S(str): pass
        class I(int): pass
        item = D(id=S(''), source=S(''), target=S('z'), cost=I(-4), ignored={'value': []})
        before = copy.deepcopy(item)
        result = minimum_arborescence(L([S(''), S('z')]), L([item]), S(''))
        self.assertEqual(result, {'edges': [''], 'parents': {'z': ''}, 'cost': -4})
        self.assertIs(type(result['cost']), int)
        self.assertEqual(item, before)

    def test_singleton_output_types_and_independence(self):
        nodes, edges = ['r'], []
        first = minimum_arborescence(nodes, edges, 'r')
        second = minimum_arborescence(nodes, edges, 'r')
        self.assertIs(type(first['cost']), int)
        self.assertIsInstance(first, dict)
        self.assertIsInstance(first['edges'], list)
        self.assertIsInstance(first['parents'], dict)
        first['edges'].append('changed')
        first['parents']['r'] = 'changed'
        first['extra'] = 'changed'
        self.assertEqual(nodes, ['r'])
        self.assertEqual(edges, [])
        self.assertEqual(second, {'edges': [], 'parents': {}, 'cost': 0})
        self.assertEqual(minimum_arborescence(nodes, edges, 'r'), second)

    def test_nontrivial_input_and_result_independence(self):
        nodes = ['z', 'a', 'r']
        edges = [edge('z', 'r', 'z', 2), edge('a', 'z', 'a', -3)]
        before = copy.deepcopy((nodes, edges))
        first = minimum_arborescence(nodes, edges, 'r')
        second = minimum_arborescence(nodes, edges, 'r')
        first['edges'].clear()
        first['parents'].clear()
        self.assertEqual(second, {'edges': ['a', 'z'], 'parents': {'a': 'z', 'z': 'r'}, 'cost': -1})
        self.assertEqual((nodes, edges), before)


if __name__ == '__main__':
    unittest.main()


