"""Independent tiny-graph enumeration and explicit public-contract examples."""
import copy
import itertools
import unittest
from dependency import dependency_plan, PlanError


def oracle(nodes, edges):
    edges = set(map(tuple, edges))
    todo = set(nodes)
    order = []
    while True:
        available = sorted(n for n in todo if not any(b == n and a in todo for a, b in edges))
        if not available:
            break
        order.append(available[0])
        todo.remove(available[0])
    cycles = []
    for size in range(1, len(todo) + 1):
        for path in itertools.permutations(sorted(todo), size):
            if path[0] == min(path) and all((path[i], path[(i + 1) % size]) in edges for i in range(size)):
                cycles.append(path)
        if cycles:
            break
    chosen = min(cycles) if cycles else ()
    return {'order': order, 'blocked': sorted(todo), 'cycle': list(chosen) + [chosen[0]] if chosen else []}


class Contract(unittest.TestCase):
    def test_exhaustive_three_nodes(self):
        nodes = ['c', 'a', 'b']
        possible = list(itertools.product(nodes, repeat=2))
        for mask in range(1 << len(possible)):
            edges = [edge for i, edge in enumerate(possible) if mask & (1 << i)]
            with self.subTest(mask=mask):
                self.assertEqual(dependency_plan(nodes, edges), oracle(nodes, edges))

    def test_prefix_and_duplicates(self):
        nodes = ['z', 'a', 'b', 'c', 'tail', 'loop']
        edges = [('b', 'a'), ['b', 'a'], ('c', 'z'), ('loop', 'loop'), ('loop', 'tail')]
        self.assertEqual(dependency_plan(nodes, edges), {
            'order': ['b', 'a', 'c', 'z'], 'blocked': ['loop', 'tail'], 'cycle': ['loop', 'loop']})

    def test_shortest_across_components(self):
        nodes = ['a', 'b', 'c', 'x', 'y', 'tail', 'free']
        edges = [('a', 'b'), ('b', 'c'), ('c', 'a'), ('x', 'y'), ('y', 'x'), ('a', 'tail')]
        self.assertEqual(dependency_plan(nodes, edges), {
            'order': ['free'], 'blocked': ['a', 'b', 'c', 'tail', 'x', 'y'], 'cycle': ['x', 'y', 'x']})

    def test_same_length_orientation_and_rotation(self):
        nodes = ['z', 'b', 'a', 'y', 'x']
        edges = [('a', 'z'), ('z', 'b'), ('b', 'a'), ('a', 'y'), ('y', 'x'), ('x', 'a')]
        self.assertEqual(dependency_plan(nodes, edges)['cycle'], ['a', 'y', 'x', 'a'])
        self.assertEqual(dependency_plan(['', 'B', 'a'], [('a', ''), ('', 'B'), ('B', 'a')])['cycle'], ['', 'B', 'a', ''])

    def test_global_self_loop(self):
        self.assertEqual(dependency_plan(['a', 'b', 'z'], [('a', 'b'), ('b', 'a'), ('z', 'z')])['cycle'], ['z', 'z'])

    def test_validation_and_atomicity(self):
        bad = [(None, []), ((), []), ([1], []), (['a', 'a'], []), (['a'], ()),
               (['a'], [None]), (['a'], ['aa']), (['a'], [('a',)]),
               (['a'], [('a', 'a', 'a')]), (['a'], [([], 'a')]),
               (['a'], [('a', 'missing')]), ([str(i) for i in range(81)], [])]
        for nodes, edges in bad:
            before = copy.deepcopy((nodes, edges))
            with self.subTest(nodes=nodes, edges=edges), self.assertRaises(PlanError):
                dependency_plan(nodes, edges)
            self.assertEqual((nodes, edges), before)
        nodes, edges = ['b', 'a'], [('b', 'a'), ('a', 'missing')]
        before = copy.deepcopy((nodes, edges))
        with self.assertRaises(PlanError):
            dependency_plan(nodes, edges)
        self.assertEqual((nodes, edges), before)

    def test_independence(self):
        for nodes, edges in [([], []), (['a', 'b'], []), (['a', 'b'], [['a', 'b'], ['b', 'a']])]:
            before = copy.deepcopy((nodes, edges))
            result = dependency_plan(nodes, edges)
            self.assertEqual(result, oracle(nodes, edges))
            self.assertEqual(set(result), {'order', 'blocked', 'cycle'})
            lists = list(result.values())
            self.assertTrue(all(isinstance(v, list) for v in lists))
            self.assertEqual(len({id(v) for v in lists}), 3)
            for value in lists:
                self.assertIsNot(value, nodes)
                self.assertIsNot(value, edges)
            result['order'].append('changed')
            result['blocked'].append('changed')
            result['cycle'].append('changed')
            self.assertEqual((nodes, edges), before)

    def test_full_bound_dense_graph(self):
        nodes = [f'n{i:02d}' for i in range(80)]
        edges = [(a, b) for a in nodes for b in nodes if a != b]
        self.assertEqual(dependency_plan(nodes, edges), {'order': [], 'blocked': nodes, 'cycle': ['n00', 'n01', 'n00']})
        dag = [(a, b) for a in nodes for b in nodes if a < b]
        self.assertEqual(dependency_plan(nodes[::-1], dag), {'order': nodes, 'blocked': [], 'cycle': []})


if __name__ == '__main__':
    unittest.main()
