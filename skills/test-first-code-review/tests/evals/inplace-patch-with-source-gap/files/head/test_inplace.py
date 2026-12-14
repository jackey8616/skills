import copy
import sys
import unittest
from unittest import mock
from jsonpatch import PatchError, apply_in_place


class InPlace(unittest.TestCase):
    def test_object_commit_and_nested_external_references(self):
        old = [1]
        document = {'old': old, 'remove': 2}
        value = []
        operations = [{'op': 'add', 'path': '/new', 'value': value},
                      {'op': 'add', 'path': '/new/-', 'value': True},
                      {'op': 'copy', 'path': '/saved', 'from': '/old'},
                      {'op': 'add', 'path': '/old/-', 'value': 3},
                      {'op': 'remove', 'path': '/remove'}]
        before = copy.deepcopy(operations)
        self.assertIs(apply_in_place(document, operations), document)
        self.assertEqual(document, {'old': [1, 3], 'new': [True], 'saved': [1]})
        self.assertIs(document['new'][0], True)
        document['saved'].append(4)
        self.assertEqual(document['old'], [1, 3])
        self.assertEqual(old, [1])
        self.assertEqual(value, [])
        self.assertEqual(operations, before)

    def test_array_commit_order_and_intermediate_root_kind(self):
        document = [0, 1, 2]
        self.assertIs(apply_in_place(document, [{'op': 'move', 'path': '/2', 'from': '/0'},
                                              {'op': 'add', 'path': '/1', 'value': 9}]), document)
        self.assertEqual(document, [1, 9, 2, 0])
        self.assertIs(apply_in_place(document, [{'op': 'replace', 'path': '', 'value': {}},
                                              {'op': 'replace', 'path': '', 'value': [7]}]), document)
        self.assertEqual(document, [7])
        obj = {'old': 1}
        self.assertIs(apply_in_place(obj, [{'op': 'replace', 'path': '', 'value': [2]},
                                         {'op': 'replace', 'path': '', 'value': {'new': 3}}]), obj)
        self.assertEqual(obj, {'new': 3})

    def test_empty_patches_and_shared_occurrences(self):
        for as_object in (False, True):
            shared = []
            document = {'a': shared, 'b': shared} if as_object else [shared, shared]
            self.assertIs(apply_in_place(document, []), document)
            left, right = (document['a'], document['b']) if as_object else document
            self.assertIsNot(left, shared)
            self.assertIsNot(right, shared)
            self.assertIsNot(left, right)
            left.append(1)
            self.assertEqual(right, [])
            self.assertEqual(shared, [])
        for document in ({}, []):
            self.assertIs(apply_in_place(document, []), document)

    def test_operation_values_may_reference_old_nested_values(self):
        old = {'v': []}
        document = {'old': old}
        operations = [{'op': 'add', 'path': '/new', 'value': old},
                      {'op': 'add', 'path': '/new/v/-', 'value': 5}]
        self.assertIs(apply_in_place(document, operations), document)
        self.assertEqual(document, {'old': {'v': []}, 'new': {'v': [5]}})
        self.assertEqual(old, {'v': []})
        self.assertIs(operations[0]['value'], old)
        document['old']['v'].append(9)
        self.assertEqual(document['new']['v'], [5])
        self.assertEqual(old, {'v': []})

    def test_late_error_and_final_kind_mismatch_are_atomic(self):
        for document in ({'v': []}, [[]]):
            before = copy.deepcopy(document)
            old = document['v'] if isinstance(document, dict) else document[0]
            path = '/v/-' if isinstance(document, dict) else '/0/-'
            cases = [[{'op': 'add', 'path': path, 'value': 1}, {'op': 'remove', 'path': '/missing'}],
                     [{'op': 'add', 'path': path, 'value': 1}, {'op': 'test', 'path': '', 'value': None}],
                     [{'op': 'replace', 'path': '', 'value': None}],
                     [{'op': 'replace', 'path': '', 'value': [] if isinstance(document, dict) else {}}],
                     [{'op': 'remove', 'path': ''}]]
            for operations in cases:
                instructions = copy.deepcopy(operations)
                with self.subTest(document=document, operations=operations), self.assertRaises(PatchError):
                    apply_in_place(document, operations)
                self.assertEqual(document, before)
                self.assertIs(document['v'] if isinstance(document, dict) else document[0], old)
                self.assertEqual(old, [])
                self.assertEqual(operations, instructions)

    def test_invalid_roots_and_operation_shapes(self):
        for document in (None, 1, True, '', (), 'x'):
            with self.subTest(document=document), self.assertRaises(PatchError):
                apply_in_place(document, [])
        for invalid in (None, {}, (), 'x', [None], [{}]):
            document = {'v': []}
            before = copy.deepcopy(invalid)
            with self.subTest(operations=invalid), self.assertRaises(PatchError):
                apply_in_place(document, invalid)
            self.assertEqual(document, {'v': []})
            self.assertEqual(invalid, before)
        class Object(dict):
            pass
        class Array(list):
            pass
        for document in (Object(x=1), Array([1])):
            self.assertIs(apply_in_place(document, []), document)

    def test_deep_commit_without_limit_changes(self):
        for object_root in (False, True):
            deep = []
            for _ in range(2000):
                deep = [deep]
            document = {'v': deep} if object_root else [deep]
            path = ('/v' if object_root else '/0') + '/0' * 2000 + '/-'
            operations = [{'op': 'add', 'path': path, 'value': 7}]
            with mock.patch.object(sys, 'setrecursionlimit', wraps=sys.setrecursionlimit) as change_limit:
                self.assertIs(apply_in_place(document, operations), document)
                change_limit.assert_not_called()
            result = document['v'] if object_root else document[0]
            original = deep
            for _ in range(2000):
                self.assertIsNot(result, original)
                result, original = result[0], original[0]
            self.assertEqual(result, [7])
            self.assertEqual(original, [])


if __name__ == '__main__':
    unittest.main()
