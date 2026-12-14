import unittest
from dependency import dependency_plan, PlanError


class Existing(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(dependency_plan([], []), {'order': [], 'blocked': [], 'cycle': []})

    def test_independent(self):
        self.assertEqual(dependency_plan(['z', 'a'], [])['order'], ['a', 'z'])

    def test_invalid(self):
        with self.assertRaises(PlanError):
            dependency_plan(['a', 'a'], [])
