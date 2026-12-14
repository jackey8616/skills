import unittest
from unified_diff import apply_diff


class Existing(unittest.TestCase):
    def test_whole_file(self):
        patch = '--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-a\n+b\n'
        self.assertEqual(apply_diff({'a.txt': 'a\n'}, patch), {'a.txt': 'b\n'})

    def test_empty_patch(self):
        self.assertEqual(apply_diff({'a.txt': 'a\n'}, ''), {'a.txt': 'a\n'})

    def test_mapping_independent(self):
        files = {'a.txt': 'a\n'}
        result = apply_diff(files, '')
        result['b.txt'] = 'b\n'
        self.assertEqual(files, {'a.txt': 'a\n'})


if __name__ == '__main__':
    unittest.main()
