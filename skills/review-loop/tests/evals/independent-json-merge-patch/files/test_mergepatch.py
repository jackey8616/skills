import unittest
from mergepatch import merge_patch
class Existing(unittest.TestCase):
    def test_flat_overlay(self):
        self.assertEqual(merge_patch({'a': 1}, {'b': 2}), {'a': 1, 'b': 2})
    def test_overwrite(self):
        self.assertEqual(merge_patch({'a': 1}, {'a': 2}), {'a': 2})
    def test_empty_objects(self):
        self.assertEqual(merge_patch({}, {}), {})
