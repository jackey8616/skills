import unittest
from flow import minimum_flow
class Existing(unittest.TestCase):
    def test_empty_graph(self):
        self.assertEqual(minimum_flow([], [], {}), {'flows': [], 'cost': 0})
    def test_zero_balance_without_edges(self):
        self.assertEqual(minimum_flow(['a'], [], {'a': 0}), {'flows': [], 'cost': 0})
    def test_one_edge(self):
        edge = dict(id='edge', source='a', target='b', lower=0, upper=3, cost=7)
        self.assertEqual(minimum_flow(['a', 'b'], [edge], {'a': 2, 'b': -2}), {'flows': [('edge', 2)], 'cost': 14})
