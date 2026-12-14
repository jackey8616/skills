import unittest
from jsonpatch import PatchError, apply_batches


class Batches(unittest.TestCase):
    def test_successive_batches(self):
        batches = [[{'op': 'add', 'path': '/v', 'value': []}],
                   [{'op': 'add', 'path': '/v/-', 'value': 3}],
                   [{'op': 'test', 'path': '/v/0', 'value': 3}]]
        self.assertEqual(apply_batches({}, batches), {'v': [3]})
        self.assertEqual(batches[0][0]['value'], [])

    def test_empty_outer_list_still_copies(self):
        document = {'v': []}
        result = apply_batches(document, [])
        result['v'].append(1)
        self.assertEqual(document, {'v': []})

    def test_empty_inner_lists(self):
        document = [1]
        self.assertEqual(apply_batches(document, [[], [], []]), [1])
        self.assertEqual(apply_batches(None, [[]]), None)

    def test_later_failure_preserves_every_input(self):
        document = {'v': []}
        replacement = []
        batches = [[{'op': 'replace', 'path': '/v', 'value': replacement}],
                   [{'op': 'add', 'path': '/v/-', 'value': 1}],
                   [{'op': 'remove', 'path': '/missing'}]]
        with self.assertRaises(PatchError):
            apply_batches(document, batches)
        self.assertEqual(document, {'v': []})
        self.assertEqual(replacement, [])
        self.assertEqual(batches[1], [{'op': 'add', 'path': '/v/-', 'value': 1}])

    def test_rejects_outer_and_inner_shapes(self):
        for invalid in (None, {}, 'x', 1, (), iter([])):
            with self.subTest(kind='outer', value=invalid), self.assertRaises(PatchError):
                apply_batches({}, invalid)
        for invalid in (None, {}, 'x', 1, ()):
            with self.subTest(kind='inner', value=invalid), self.assertRaises(PatchError):
                apply_batches({}, [[], invalid])

    def test_root_change_and_failed_assertion(self):
        self.assertEqual(apply_batches({'v': 1}, [[{'op': 'replace', 'path': '', 'value': [0]}],
                                                [{'op': 'remove', 'path': '/0'}]]), [])
        with self.assertRaises(PatchError):
            apply_batches(1, [[{'op': 'test', 'path': '', 'value': 2}]])

    def test_deep_and_shared_values(self):
        shared = []
        result = apply_batches([shared, shared], [[]])
        result[0].append(1)
        self.assertEqual(result[1], [])
        self.assertEqual(shared, [])
        deep = None
        for _ in range(2000):
            deep = [deep]
        result = apply_batches(deep, [[], []])
        original = deep
        for _ in range(2000):
            self.assertIsNot(result, original)
            result, original = result[0], original[0]
        self.assertIsNone(result)


if __name__ == '__main__':
    unittest.main()
