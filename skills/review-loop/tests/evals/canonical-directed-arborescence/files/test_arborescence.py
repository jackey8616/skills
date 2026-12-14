import unittest
from arborescence import minimum_arborescence

class ArborescenceTests(unittest.TestCase):
    def test_single_vertex(self):
        self.assertEqual(minimum_arborescence(['r'], [], 'r'),
                         {'edges': [], 'parents': {}, 'cost': 0})

    def test_single_vertex_loop(self):
        edges = [{'id': 'loop', 'source': 'r', 'target': 'r', 'cost': -5}]
        self.assertEqual(minimum_arborescence(['r'], edges, 'r'),
                         {'edges': [], 'parents': {}, 'cost': 0})

if __name__ == '__main__':
    unittest.main()
