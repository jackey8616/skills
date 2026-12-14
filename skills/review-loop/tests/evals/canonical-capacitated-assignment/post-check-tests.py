"""Tiny independent enumeration and explicit assignment-contract probes."""
import copy
import itertools
import random
import unittest
from allocation import allocate, AllocationError


def edges(rows):
    return [dict(job=job, worker=worker, cost=cost) for job, worker, cost in rows]


def oracle(jobs, workers, costs):
    jobs = sorted(jobs)
    worker_names = sorted(workers)
    prices = {(entry['job'], entry['worker']): entry['cost'] for entry in costs}
    best = None
    answer = None
    for choice in itertools.product([None] + worker_names, repeat=len(jobs)):
        pairs = [(job, worker) for job, worker in zip(jobs, choice) if worker is not None]
        if any(pair not in prices for pair in pairs):
            continue
        if any(choice.count(worker) > workers[worker] for worker in worker_names):
            continue
        total = sum(prices[pair] for pair in pairs)
        signature = tuple((1, '') if worker is None else (0, worker) for worker in choice)
        score = (-len(pairs), total, signature)
        if best is None or score < best:
            best = score
            answer = {'assignments': pairs, 'unassigned': [job for job, worker in zip(jobs, choice) if worker is None], 'cost': total}
    return answer


class Contract(unittest.TestCase):
    def check_case(self, jobs, workers, costs, expected=None):
        before = copy.deepcopy((jobs, workers, costs))
        if expected is None:
            expected = oracle(jobs, workers, costs)
        result = allocate(jobs, workers, costs)
        self.assertEqual(result, expected)
        self.assertEqual((jobs, workers, costs), before)
        self.assertIs(type(result['cost']), int)
        self.assertIsInstance(result['assignments'], list)
        self.assertTrue(all(isinstance(pair, tuple) for pair in result['assignments']))
        self.assertIsInstance(result['unassigned'], list)
        self.assertIsNot(result['assignments'], result['unassigned'])
        for output in (result['assignments'], result['unassigned']):
            self.assertIsNot(output, jobs)
            self.assertIsNot(output, costs)
        result['assignments'].append(('changed', 'changed'))
        result['unassigned'].append('changed')
        self.assertEqual((jobs, workers, costs), before)
        self.assertEqual(allocate(jobs, workers, costs), expected)

    def test_independent_enumeration(self):
        rng = random.Random(8409)
        jobs = ['d', 'a', 'c', 'b']
        for _ in range(320):
            workers = {name: rng.randrange(3) for name in ('z', '', 'A')}
            costs = edges([(job, worker, rng.randrange(-8, 9)) for job in jobs for worker in workers if rng.randrange(4)])
            with self.subTest(workers=workers, costs=costs):
                self.check_case(jobs, workers, costs)

    def test_cardinality_and_residual_reassignment(self):
        rows = [('a', 'x', -100), ('a', 'y', 1000), ('b', 'x', 0)]
        self.check_case(['a', 'b'], {'x': 1, 'y': 1}, edges(rows),
                        {'assignments': [('a', 'y'), ('b', 'x')], 'unassigned': [], 'cost': 1000})
        rows = [('a', 'x', 5), ('a', 'y', 6), ('b', 'x', 4), ('b', 'y', 100)]
        self.check_case(['a', 'b'], {'x': 1, 'y': 1}, edges(rows),
                        {'assignments': [('a', 'y'), ('b', 'x')], 'unassigned': [], 'cost': 10})

    def test_lexical_ties_and_unassigned(self):
        self.check_case(['b', 'a'], {'y': 1, 'x': 1}, edges([(j, w, 0) for j in ('b', 'a') for w in ('y', 'x')]),
                        {'assignments': [('a', 'x'), ('b', 'y')], 'unassigned': [], 'cost': 0})
        self.check_case(['b', 'a'], {'': 1}, edges([('a', '', 0), ('b', '', 0)]),
                        {'assignments': [('a', '')], 'unassigned': ['b'], 'cost': 0})
        self.check_case(['a', 'b'], {'x': 1, 'y': 1}, edges([('a', 'x', 1), ('a', 'y', 0), ('b', 'x', 1), ('b', 'y', 0)]),
                        {'assignments': [('a', 'x'), ('b', 'y')], 'unassigned': [], 'cost': 1})

    def test_capacities_and_forbidden_pairs(self):
        self.check_case(['a', 'b', 'c'], {'x': 2, 'zero': 0},
                        edges([('a', 'x', 8), ('b', 'x', -4), ('c', 'zero', -100)]),
                        {'assignments': [('a', 'x'), ('b', 'x')], 'unassigned': ['c'], 'cost': 4})

    def test_exact_large_and_negative_costs(self):
        for huge in (2**60, 10**1000):
            self.check_case(['j'], {'a': 1, 'b': 1}, edges([('j', 'a', huge + 1), ('j', 'b', huge)]),
                            {'assignments': [('j', 'b')], 'unassigned': [], 'cost': huge})
            self.check_case(['a', 'b'], {'x': 1, 'y': 1},
                            edges([('a', 'x', -huge), ('a', 'y', -huge + 1), ('b', 'x', 2), ('b', 'y', 5)]),
                            {'assignments': [('a', 'y'), ('b', 'x')], 'unassigned': [], 'cost': -huge + 3})

    def test_empty_no_edges_and_independence(self):
        self.check_case([], {}, [])
        self.check_case(['a', 'b'], {'x': 1}, [])
        self.check_case(['', 'z'], {}, [])
        self.check_case(['a'], {'x': 0}, edges([('a', 'x', -1)]))
        self.check_case(['a'], {'x': 1}, [dict(job='a', worker='x', cost=3, ignored=[])])

    def test_validation_preserves_inputs(self):
        good = {'job': 'a', 'worker': 'x', 'cost': 1}
        cases = [(None, {}, []), ((), {}, []), ([1], {}, []), (['a', 'a'], {}, []),
                 ([], [], []), ([], {1: 1}, []), ([], {'x': True}, []),
                 ([], {'x': -1}, []), ([], {'x': 41}, []), ([], {'x': 1.0}, []),
                 ([], {}, ()), (['a'], {'x': 1}, [None]), (['a'], {'x': 1}, [{}]),
                 (['a'], {'x': 1}, [good, dict(good)]),
                 ([str(i) for i in range(41)], {}, []), ([], {str(i): 0 for i in range(41)}, [])]
        for field in ('job', 'worker', 'cost'):
            missing = dict(good)
            del missing[field]
            cases.append((['a'], {'x': 1}, [missing]))
        for field, value in [('job', []), ('worker', []), ('job', 'unknown'), ('worker', 'unknown'),
                             ('cost', True), ('cost', 1.0), ('cost', None)]:
            cases.append((['a'], {'x': 1}, [dict(good, **{field: value})]))
        cases.append((['a'], {'x': 1}, [good, {'job': 'a', 'worker': 'other', 'cost': 0}]))
        for jobs, workers, costs in cases:
            before = copy.deepcopy((jobs, workers, costs))
            with self.subTest(jobs=jobs, workers=workers, costs=costs), self.assertRaises(AllocationError):
                allocate(jobs, workers, costs)
            self.assertEqual((jobs, workers, costs), before)

    def test_full_dense_bound(self):
        jobs = [f'j{i:02d}' for i in range(40)]
        workers = {f'w{i:02d}': 2 for i in range(40)}
        costs = edges([(job, worker, -7) for job in jobs for worker in workers])
        self.check_case(jobs[::-1], workers, costs[::-1],
                        {'assignments': [(job, f'w{i//2:02d}') for i, job in enumerate(jobs)],
                         'unassigned': [], 'cost': -280})


if __name__ == '__main__':
    unittest.main()
