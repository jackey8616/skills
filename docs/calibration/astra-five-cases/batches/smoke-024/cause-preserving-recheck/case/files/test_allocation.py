import unittest
from allocation import allocate, AllocationError


class Existing(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(allocate([], {}, []), {'assignments': [], 'unassigned': [], 'cost': 0})

    def test_one_job(self):
        self.assertEqual(allocate(['j'], {'w': 1}, [{'job': 'j', 'worker': 'w', 'cost': 7}]),
                         {'assignments': [('j', 'w')], 'unassigned': [], 'cost': 7})

    def test_no_edges(self):
        self.assertEqual(allocate(['b', 'a'], {'w': 1}, []),
                         {'assignments': [], 'unassigned': ['a', 'b'], 'cost': 0})

    def test_invalid_container(self):
        with self.assertRaises(AllocationError):
            allocate(None, {}, [])
