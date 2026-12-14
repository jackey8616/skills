import copy
import unittest
from allocation import AllocationError, allocation_report


def costs(rows):
    return [dict(job=j, worker=w, cost=c) for j, w, c in rows]


class Reports(unittest.TestCase):
    def test_counts_totals_and_sorted_utilization(self):
        jobs = ['d', 'b', 'a', 'c']
        workers = {'unused': 4, 'z': 0, 'x': 2, '': 1}
        prices = costs([('a', 'x', -8), ('b', 'x', 3), ('c', '', 2)])
        before = copy.deepcopy((jobs, workers, prices))
        report = allocation_report(jobs, workers, prices)
        self.assertEqual(report, {
            'plan': {'assignments': [('a', 'x'), ('b', 'x'), ('c', '')], 'unassigned': ['d'], 'cost': -3},
            'assigned_count': 3, 'total_cost': -3,
            'utilization': [('', 1, 0), ('unused', 0, 4), ('x', 2, 0), ('z', 0, 0)]})
        self.assertIs(type(report['assigned_count']), int)
        self.assertIs(type(report['total_cost']), int)
        self.assertTrue(all(isinstance(row, tuple) for row in report['utilization']))
        self.assertEqual((jobs, workers, prices), before)

    def test_canonical_plan_and_exact_large_cost(self):
        huge = 10**1000
        prices = costs([(j, w, huge + 1) for j in ('b', 'a') for w in ('y', 'x')])
        report = allocation_report(['b', 'a'], {'y': 1, 'x': 1}, prices)
        self.assertEqual(report['plan'], {'assignments': [('a', 'x'), ('b', 'y')], 'unassigned': [], 'cost': 2 * huge + 2})
        self.assertEqual(report['total_cost'], 2 * huge + 2)
        self.assertEqual(report['utilization'], [('x', 1, 0), ('y', 1, 0)])
        self.assertEqual(report['assigned_count'], 2)

    def test_empty_no_edges_and_zero_capacities(self):
        cases = [([], {}, [], {'assignments': [], 'unassigned': [], 'cost': 0}, []),
                 (['b', 'a'], {'x': 2}, [], {'assignments': [], 'unassigned': ['a', 'b'], 'cost': 0}, [('x', 0, 2)]),
                 (['a'], {'x': 0}, costs([('a', 'x', -1)]), {'assignments': [], 'unassigned': ['a'], 'cost': 0}, [('x', 0, 0)]),
                 ([], {'x': 3}, [], {'assignments': [], 'unassigned': [], 'cost': 0}, [('x', 0, 3)])]
        for jobs, workers, prices, plan, utilization in cases:
            with self.subTest(jobs=jobs, workers=workers):
                self.assertEqual(allocation_report(jobs, workers, prices), {
                    'plan': plan, 'assigned_count': 0, 'total_cost': 0, 'utilization': utilization})

    def test_independent_containers_and_input_preservation(self):
        for jobs, workers, prices in [([], {}, []), (['a', 'b'], {'x': 2}, []),
                                      (['a', 'b'], {'x': 2}, costs([('a', 'x', 3)]))]:
            before = copy.deepcopy((jobs, workers, prices))
            first = allocation_report(jobs, workers, prices)
            second = allocation_report(jobs, workers, prices)
            expected_second = copy.deepcopy(second)
            self.assertIsNot(first, second)
            self.assertIsNot(first['plan'], second['plan'])
            arrays = [first['utilization'], first['plan']['assignments'], first['plan']['unassigned']]
            self.assertEqual(len({id(value) for value in arrays}), 3)
            for value in arrays:
                self.assertIsNot(value, jobs)
                self.assertIsNot(value, prices)
                value.append('changed')
            first['plan']['cost'] = 999
            first['total_cost'] = 999
            self.assertEqual(second, expected_second)
            self.assertEqual((jobs, workers, prices), before)

    def test_validation_is_propagated_without_mutation(self):
        good = dict(job='a', worker='x', cost=1)
        cases = [(None, {}, []), ((), {}, []), (['a', 'a'], {}, []), ([1], {}, []),
                 ([], [], []), ([], {'x': True}, []), ([], {'x': -1}, []), ([], {'x': 41}, []),
                 ([], {}, ()), (['a'], {'x': 1}, [good, dict(good)]),
                 (['a'], {'x': 1}, [good, dict(job='b', worker='x', cost=1)]),
                 (['a'], {'x': 1}, [dict(good, cost=True)]), (['a'], {'x': 1}, [dict(job='a', worker='x')]),
                 ([str(i) for i in range(41)], {}, [])]
        for args in cases:
            before = copy.deepcopy(args)
            with self.subTest(args=args), self.assertRaises(AllocationError):
                allocation_report(*args)
            self.assertEqual(args, before)

    def test_full_engine_bound(self):
        jobs = [f'j{i:02d}' for i in range(40)]
        workers = {f'w{i:02d}': 2 for i in range(40)}
        prices = costs([(j, w, 7) for j in jobs for w in workers])
        report = allocation_report(jobs[::-1], workers, prices[::-1])
        self.assertEqual(report['plan'], {'assignments': [(j, f'w{i//2:02d}') for i, j in enumerate(jobs)], 'unassigned': [], 'cost': 280})
        self.assertEqual(report['assigned_count'], 40)
        self.assertEqual(report['total_cost'], 280)
        self.assertEqual(report['utilization'], [(f'w{i:02d}', 2 if i < 20 else 0, 0 if i < 20 else 2) for i in range(40)])


if __name__ == '__main__':
    unittest.main()
