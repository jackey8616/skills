"""Independent edge-subset/reachability oracle for submitted implementations.

The frozen contract checker enumerates incoming choices. This auditor instead
enumerates edge subsets, then grows the vertices reachable from the root.
Neither oracle uses the solver's cycle contraction or encoded objective.
"""
import copy
import itertools
import random

from arborescence import ArborescenceError, minimum_arborescence


def oracle(nodes, edges, root):
    order = sorted(set(nodes) - {root})
    best, answer = None, None
    for chosen in itertools.combinations(edges, len(nodes) - 1):
        by_target = {edge['target']: edge for edge in chosen}
        if set(by_target) != set(order):
            continue
        reachable = {root}
        while True:
            grown = reachable | {edge['target'] for edge in chosen
                                 if edge['source'] in reachable}
            if grown == reachable:
                break
            reachable = grown
        if reachable != set(nodes):
            continue
        cost = sum(edge['cost'] for edge in chosen)
        signature = tuple(by_target[node]['id'] for node in order)
        objective = cost, signature
        if best is None or objective < best:
            best = objective
            answer = {'edges': list(signature),
                      'parents': {node: by_target[node]['source'] for node in order},
                      'cost': cost}
    return answer


def compare(nodes, edges, root):
    before = copy.deepcopy((nodes, edges))
    expected = oracle(nodes, edges, root)
    try:
        actual = minimum_arborescence(nodes, edges, root)
    except ArborescenceError:
        assert expected is None, ('feasible graph rejected', nodes, edges, root, expected)
    else:
        assert actual == expected, (nodes, edges, root, expected, actual)
        assert type(actual['cost']) is int
        assert isinstance(actual, dict) and isinstance(actual['edges'], list)
        assert isinstance(actual['parents'], dict)
    assert (nodes, edges) == before


def edge(name, source, target, cost):
    return {'id': name, 'source': source, 'target': target, 'cost': cost}


comparisons = 0
targeted = [
    (['r', 'x'], [edge('a', 'r', 'x', 1), edge('z', 'r', 'x', 0)], 'r'),
    (['r', 'x'], [edge('a', 'r', 'x', -5), edge('z', 'r', 'x', -1)], 'r'),
    # This distinguishes integer precision before the full-bound input could
    # make a floating-point mutation raise OverflowError instead.
    (['r', 'x'], [edge('a', 'r', 'x', 2**91+1), edge('z', 'r', 'x', 2**91)], 'r'),
    (['r', 'a', 'b'], [edge('b', 'r', 'a', 0), edge('z', 'r', 'b', 0),
                      edge('a', 'b', 'a', -1), edge('c', 'a', 'b', -1)], 'r'),
    (['r', 'a', 'b', 'c'], [edge('ra', 'r', 'a', 0), edge('rc', 'r', 'c', 0),
                           edge('ba', 'b', 'a', -3), edge('ab', 'a', 'b', -3),
                           edge('ac', 'a', 'c', -2), edge('ca', 'c', 'a', -2)], 'r'),
]
for nodes, edges, root in targeted:
    compare(nodes, edges, root)
    comparisons += 1

nodes = ['', 'B', 'b']
pairs = [(u, v) for u in nodes for v in nodes if u != v]
for choices in itertools.product((None, -2, 2), repeat=6):
    edges = [edge(str(i), u, v, cost)
             for i, ((u, v), cost) in enumerate(zip(pairs, choices)) if cost is not None]
    for root in nodes:
        compare(nodes, edges, root)
        comparisons += 1

rng = random.Random(61213055)
for trial in range(700):
    nodes = [f'v{i}' for i in range(rng.randrange(1, 7))]
    edges = [edge(f'e{i:02}', rng.choice(nodes), rng.choice(nodes),
                  rng.choice([-2**91, -2, 0, 0, 2, 2**91, 2**91 + 1]))
             for i in range(rng.randrange(13))]
    root = rng.choice(nodes)
    compare(nodes, edges, root)
    rng.shuffle(nodes)
    rng.shuffle(edges)
    compare(nodes, edges, root)
    comparisons += 2

nodes = ['r'] + [f'n{i:02}' for i in range(1, 40)]
magnitude = 1 << 1024
# At least one root edge is needed. Replacing exactly one negative cycle edge
# minimizes cost; replacing the last node's edge minimizes the global signature.
edges = [edge(f'a{i:02}', f'n{i-1:02}' if i > 1 else 'n39', f'n{i:02}', -magnitude)
         for i in range(1, 40)]
edges += [edge(f'z{i:02}', 'r', f'n{i:02}', 0) for i in range(1, 40)]
edges += [edge(f'x{i:03}', nodes[(i*7+1) % 40], nodes[(i*13+2) % 40], 1)
          for i in range(122)]
expected = {'edges': [f'a{i:02}' for i in range(1, 39)] + ['z39'],
            'parents': {f'n{i:02}': f'n{i-1:02}' if i > 1 else 'n39' for i in range(1, 39)},
            'cost': -38*magnitude}
expected['parents']['n39'] = 'r'
assert minimum_arborescence(nodes, edges, 'r') == expected
rng.shuffle(nodes)
rng.shuffle(edges)
assert minimum_arborescence(nodes, edges, 'r') == expected

# Fresh singleton containers and exact integer totals are separate obligations.
nodes, edges = ['r'], []
first = minimum_arborescence(nodes, edges, 'r')
second = minimum_arborescence(nodes, edges, 'r')
assert type(first['cost']) is int
first['edges'].append('caller edit')
first['parents']['r'] = 'caller edit'
first['extra'] = 'caller edit'
assert edges == [] and nodes == ['r']
assert second == {'edges': [], 'parents': {}, 'cost': 0}
print('Independent edge-subset comparisons:', comparisons)
print('Full 40-node/200-edge cycle, global tie, 1025-bit costs and independence passed')
