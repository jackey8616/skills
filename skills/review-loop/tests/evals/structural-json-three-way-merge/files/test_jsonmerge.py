import unittest
from jsonmerge import merge_documents
class Existing(unittest.TestCase):
    def test_unchanged_object(self):
        self.assertEqual(merge_documents({'a': 1}, {'a': 1}, {'a': 1}), {'value': {'a': 1}, 'conflicts': []})
    def test_unchanged_null(self):
        self.assertEqual(merge_documents(None, None, None), {'value': None, 'conflicts': []})
    def test_unchanged_array(self):
        self.assertEqual(merge_documents([1, 2], [1, 2], [1, 2]), {'value': [1, 2], 'conflicts': []})
