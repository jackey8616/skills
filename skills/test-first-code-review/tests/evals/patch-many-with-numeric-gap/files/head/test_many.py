import copy
import sys
import unittest
from unittest import mock
from jsonpatch import PatchError, apply_many


class Many(unittest.TestCase):
    def test_complete_patch_and_document_order(self):
        documents = [{'v': [1]}, {'v': [2, 3]}]
        operations = [{'op': 'add', 'path': '/v/-', 'value': 4},
                      {'op': 'copy', 'path': '/saved', 'from': '/v'},
                      {'op': 'move', 'path': '/v/-', 'from': '/v/0'},
                      {'op': 'replace', 'path': '/flag', 'value': True}]
        for document in documents:
            document['flag'] = False
        before = copy.deepcopy((documents, operations))
        result = apply_many(documents, operations)
        self.assertEqual(result, [{'v': [4, 1], 'saved': [1, 4], 'flag': True},
                                  {'v': [3, 4, 2], 'saved': [2, 3, 4], 'flag': True}])
        self.assertTrue(all(item['flag'] is True for item in result))
        self.assertEqual((documents, operations), before)
        result[0]['v'].append(9)
        self.assertEqual(result[0]['saved'], [1, 4])
        self.assertEqual(result[1]['v'], [3, 4, 2])
        self.assertEqual((documents, operations), before)

    def test_empty_documents_and_argument_shapes(self):
        documents = []
        operations = [{'op': 'remove', 'path': '/missing'}]
        self.assertEqual(apply_many(documents, operations), [])
        self.assertIsNot(apply_many(documents, []), documents)
        self.assertEqual(operations, [{'op': 'remove', 'path': '/missing'}])
        for invalid in (None, {}, (), 'x', 1, iter([])):
            with self.subTest(argument='documents', value=invalid), self.assertRaises(PatchError):
                apply_many(invalid, [])
            for documents in ([], [{}]):
                with self.subTest(argument='operations', value=invalid), self.assertRaises(PatchError):
                    apply_many(documents, invalid)

    def test_empty_operations_and_repeated_documents(self):
        shared = []
        document = {'v': [shared, shared]}
        documents = [document, document]
        result = apply_many(documents, [])
        self.assertEqual(result, [{'v': [[], []]}, {'v': [[], []]}])
        self.assertIsNot(result, documents)
        result[0]['v'][0].append(1)
        self.assertEqual(result, [{'v': [[1], []]}, {'v': [[], []]}])
        self.assertEqual(documents, [{'v': [[], []]}, {'v': [[], []]}])
        result[1]['v'][1].append(2)
        self.assertEqual(shared, [])
        self.assertEqual(result[0]['v'], [[1], []])

    def test_operation_values_and_root_results(self):
        shared = []
        value = [shared, shared]
        documents = [None, {'x': 1}]
        operations = [{'op': 'replace', 'path': '', 'value': value},
                      {'op': 'add', 'path': '/0/-', 'value': 7}]
        before = copy.deepcopy((documents, operations))
        result = apply_many(documents, operations)
        self.assertEqual(result, [[[7], []], [[7], []]])
        result[0][1].append(8)
        self.assertEqual(result[1], [[7], []])
        self.assertEqual(result[0][0], [7])
        self.assertEqual((documents, operations), before)
        self.assertEqual(apply_many([None, []], [{'op': 'add', 'path': '', 'value': True}]), [True, True])
        self.assertTrue(all(value is True for value in apply_many([None, []], [{'op': 'replace', 'path': '', 'value': True}])))

    def test_later_failure_is_atomic(self):
        documents = [{'v': []}, {'other': []}]
        replacement = []
        operations = [{'op': 'add', 'path': '/new', 'value': replacement},
                      {'op': 'add', 'path': '/new/-', 'value': 1},
                      {'op': 'remove', 'path': '/v'}]
        before = copy.deepcopy((documents, operations))
        with self.assertRaises(PatchError):
            apply_many(documents, operations)
        self.assertEqual((documents, operations), before)
        self.assertEqual(replacement, [])
        for invalid in ([None], [{}], [{'op': 'test', 'path': ''}],
                        [{'op': 'unknown', 'path': ''}], [{'op': 'copy', 'path': '/x'}]):
            before = copy.deepcopy(invalid)
            with self.subTest(invalid=invalid), self.assertRaises(PatchError):
                apply_many([{}], invalid)
            self.assertEqual(invalid, before)

    def test_assertions_in_every_document(self):
        documents = [{'v': 1}, {'v': 2}]
        operations = [{'op': 'test', 'path': '/v', 'value': 1}]
        before = copy.deepcopy((documents, operations))
        with self.assertRaises(PatchError):
            apply_many(documents, operations)
        self.assertEqual((documents, operations), before)
        self.assertEqual(apply_many([{'v': 1}, {'v': 1}], operations), [{'v': 1}, {'v': 1}])
        self.assertEqual(apply_many([{}, {}], [{'op': 'add', 'path': '/v', 'value': 2},
                                            {'op': 'test', 'path': '/v', 'value': 2}]), [{'v': 2}, {'v': 2}])

    def test_deep_independence_and_edit(self):
        deep = []
        for _ in range(2000):
            deep = [deep]
        path = '/0' * 2000
        for operations, leaf in (([], []), ([{'op': 'add', 'path': path + '/-', 'value': 7}], [7])):
            with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as change_limit:
                result = apply_many([deep, deep], operations)
                change_limit.assert_not_called()
            left, right, original = result[0], result[1], deep
            for _ in range(2000):
                self.assertIsNot(left, right)
                self.assertIsNot(left, original)
                self.assertIsNot(right, original)
                left, right, original = left[0], right[0], original[0]
            self.assertEqual(left, leaf)
            self.assertEqual(right, leaf)
            left.append(9)
            self.assertEqual(right, leaf)
            self.assertEqual(original, [])


if __name__ == '__main__':
    unittest.main()
