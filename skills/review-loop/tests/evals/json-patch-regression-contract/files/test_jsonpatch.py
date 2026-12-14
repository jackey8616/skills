import unittest
from jsonpatch import apply_patch


class ExistingAddTests(unittest.TestCase):
    def test_add_member(self):
        original = {'a': 1}
        self.assertEqual(apply_patch(original, [{'op': 'add', 'path': '/b', 'value': 2}]), {'a': 1, 'b': 2})
        self.assertEqual(original, {'a': 1})

    def test_replace_root(self):
        self.assertEqual(apply_patch({}, [{'op': 'add', 'path': '', 'value': [1]}]), [1])

    def test_value_is_copied(self):
        value = {'items': []}
        result = apply_patch({}, [{'op': 'add', 'path': '/x', 'value': value}])
        result['x']['items'].append(1)
        self.assertEqual(value, {'items': []})
