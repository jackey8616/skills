"""A bounded point-map oracle independent of the interval implementation."""
import copy
import random
import unittest
from interval_map import RangeError, edit_intervals


def segment(start, end, value):
    return {'start': start, 'end': end, 'value': value}


def operation(kind, start, end, **extra):
    return dict(op=kind, start=start, end=end, **extra)


def value_key(value):
    if isinstance(value, bool):
        return ('boolean', value)
    if isinstance(value, (int, float)):
        return ('number', value)
    if isinstance(value, list):
        return ('array', tuple(value_key(item) for item in value))
    if isinstance(value, dict):
        return ('object', tuple(sorted((name, value_key(item)) for name, item in value.items())))
    return (type(value).__name__, value)


def compress(cells):
    result = []
    for position, value in sorted(cells.items()):
        if result and result[-1]['end'] == position and value_key(result[-1]['value']) == value_key(value):
            result[-1]['end'] += 1
        else:
            result.append(segment(position, position + 1, copy.deepcopy(value)))
    return result


def point_oracle(segments, operations):
    cells = {point: copy.deepcopy(item['value']) for item in segments
             for point in range(item['start'], item['end'])}
    for item in operations:
        start, end, kind = item['start'], item['end'], item['op']
        if kind == 'assign':
            cells.update({point: copy.deepcopy(item['value']) for point in range(start, end)})
        elif kind == 'unassign':
            cells = {point: value for point, value in cells.items() if not start <= point < end}
        elif kind == 'splice':
            after = {}
            for point, value in cells.items():
                if point < start:
                    after[point] = value
                elif point >= end:
                    after[point + item['length'] - (end - start)] = value
            cells = after
        elif kind == 'copy':
            at = item['at']
            copied = {point - start + at: copy.deepcopy(value) for point, value in cells.items()
                      if start <= point < end}
            cells = {point: value for point, value in cells.items() if not at <= point < at + end - start}
            cells.update(copied)
    return compress(cells)


class Contract(unittest.TestCase):
    def test_seeded_point_oracle(self):
        random_source = random.Random(61937)
        values = [None, False, True, 0, 1, 1.0, 'x', [], [1], {'a': [1]}]
        for case in range(600):
            cells = {point: random_source.choice(values) for point in range(-5, 6)
                     if random_source.randrange(3)}
            segments = compress(cells)
            operations = []
            for _ in range(5):
                start, end = sorted((random_source.randrange(-6, 8), random_source.randrange(-6, 8)))
                kind = random_source.choice(('assign', 'unassign', 'splice', 'copy'))
                extra = ({'value': random_source.choice(values)} if kind == 'assign' else
                         {'length': random_source.randrange(5)} if kind == 'splice' else
                         {'at': random_source.randrange(-6, 8)} if kind == 'copy' else {})
                operations.append(operation(kind, start, end, **extra))
            with self.subTest(case=case, segments=segments, operations=operations):
                original = copy.deepcopy((segments, operations))
                actual = edit_intervals(segments, operations)
                self.assertEqual(actual, point_oracle(segments, operations))
                self.assertEqual((segments, operations), original)
                self.assertTrue(all(set(item) == {'start', 'end', 'value'} for item in actual))

    def test_clipping_splicing_and_copy_holes(self):
        rows = [
            ([segment(0, 10, 'a')], [operation('assign', 3, 7, value='b')],
             [segment(0, 3, 'a'), segment(3, 7, 'b'), segment(7, 10, 'a')]),
            ([segment(0, 10, 'a')], [operation('unassign', 3, 7)],
             [segment(0, 3, 'a'), segment(7, 10, 'a')]),
            ([segment(0, 10, 'a')], [operation('splice', 3, 7, length=2)],
             [segment(0, 3, 'a'), segment(5, 8, 'a')]),
            ([segment(0, 10, 'a')], [operation('splice', 3, 7, length=0)],
             [segment(0, 6, 'a')]),
            ([segment(0, 10, 'a')], [operation('splice', 3, 3, length=2)],
             [segment(0, 3, 'a'), segment(5, 12, 'a')]),
            ([segment(0, 2, 'a'), segment(4, 6, 'b'), segment(10, 16, 'old')],
             [operation('copy', 0, 6, at=10)],
             [segment(0, 2, 'a'), segment(4, 6, 'b'), segment(10, 12, 'a'), segment(14, 16, 'b')]),
            ([segment(0, 2, 'a'), segment(2, 4, 'b')], [operation('copy', 0, 4, at=1)],
             [segment(0, 3, 'a'), segment(3, 5, 'b')]),
            ([segment(0, 2, 'a'), segment(2, 4, 'b')], [operation('copy', 0, 4, at=-1)],
             [segment(-1, 1, 'a'), segment(1, 4, 'b')]),
            ([segment(0, 2, 'a')], [operation('copy', 5, 7, at=0)], []),
        ]
        for segments, operations, expected in rows:
            with self.subTest(segments=segments, operations=operations):
                self.assertEqual(point_oracle(segments, operations), expected)
                self.assertEqual(edit_intervals(segments, operations), expected)

    def test_canonical_json_equality(self):
        self.assertEqual(edit_intervals([segment(0, 1, {'b': [1], 'a': None}),
                                         segment(1, 2, {'a': None, 'b': [1]})], []),
                         [segment(0, 2, {'b': [1], 'a': None})])
        numeric = edit_intervals([segment(0, 1, 1.0), segment(1, 2, 1)], [])
        self.assertEqual(numeric, [segment(0, 2, 1.0)])
        self.assertIsInstance(numeric[0]['value'], float)
        for first, second in [(True, 1), (False, 0), (True, False), ([1, 2], [2, 1]),
                              ([1], [1, 2]), ({'a': 1}, {'b': 1}), (None, 'null')]:
            self.assertEqual(len(edit_intervals([segment(0, 1, first), segment(1, 2, second)], [])), 2)
        self.assertEqual(edit_intervals([segment(0, 1, 'a'), segment(2, 3, 'a')], []),
                         [segment(0, 1, 'a'), segment(2, 3, 'a')])

    def test_no_op_and_changed_output_independence(self):
        for operations in ([], [operation('unassign', 0, 0)],
                           [operation('splice', 0, 0, length=0)], [operation('copy', 0, 0, at=8)],
                           [operation('assign', 0, 0, value=[])], [operation('copy', 0, 1, at=4)]):
            shared = []
            segments = [segment(0, 1, [shared, shared])]
            result = edit_intervals(segments, operations)
            self.assertIsNot(result, segments)
            self.assertIsNot(result[0], segments[0])
            result[0]['value'][0].append('x')
            self.assertEqual(segments[0]['value'], [[], []])
            self.assertEqual(result[0]['value'][1], [])
            if len(result) == 2:
                self.assertEqual(result[1]['value'], [[], []])
        value = {'nested': []}
        operations = [operation('assign', -1, 2, value=value), operation('copy', -1, 2, at=5)]
        result = edit_intervals([], operations)
        result[0]['value']['nested'].append(1)
        self.assertEqual(value, {'nested': []})
        self.assertEqual(result[1]['value'], {'nested': []})

    def test_validation_and_late_failure(self):
        bad_segments = [None, {}, (), [None], [[]], [{}], [segment(0, 0, 1)],
                        [segment(2, 1, 1)], [segment(False, 1, 1)], [segment(0, 1.0, 1)],
                        [{'start': 0, 'end': 1}], [segment(0, 3, 1), segment(2, 4, 2)],
                        [segment(2, 3, 1), segment(0, 1, 2)]]
        for segments in bad_segments:
            with self.subTest(segments=segments), self.assertRaises(RangeError):
                edit_intervals(segments, [])
        bad_operations = [None, {}, (), [None], [[]], [{}], [operation([], 0, 1)],
                          [operation('missing', 0, 1)], [operation('assign', 0, 0)],
                          [{'op': 'unassign', 'start': 0}], [operation('unassign', 1, 0)],
                          [operation('unassign', 0, True)], [operation('splice', 0, 0)],
                          [operation('splice', 0, 0, length=-1)], [operation('splice', 0, 0, length=True)],
                          [operation('copy', 0, 0)], [operation('copy', 0, 0, at=1.0)]]
        for operations in bad_operations:
            segments = [segment(0, 1, {'nested': []})]
            original = copy.deepcopy((segments, operations))
            with self.subTest(operations=operations), self.assertRaises(RangeError):
                edit_intervals(segments, operations)
            self.assertEqual((segments, operations), original)
        value, segments = [], [segment(0, 1, [])]
        operations = [operation('assign', 0, 2, value=value), operation('splice', 0, 1, length=2), {}]
        with self.assertRaises(RangeError):
            edit_intervals(segments, operations)
        self.assertEqual(segments, [segment(0, 1, [])])
        self.assertEqual(value, [])
        self.assertEqual(edit_intervals([dict(start=0, end=1, value=None, ignored=7)],
                                        [dict(op='assign', start=2, end=3, value=None, ignored=8)]),
                         [segment(0, 1, None), segment(2, 3, None)])

    def test_coordinate_magnitude_and_operation_bound(self):
        huge = 10 ** 100
        self.assertEqual(edit_intervals([segment(-huge, huge, 'a')],
                                        [operation('splice', 0, 0, length=3)]),
                         [segment(-huge, 0, 'a'), segment(3, huge + 3, 'a')])
        self.assertEqual(edit_intervals([segment(0, huge, 'a')], [operation('copy', 0, huge, at=2 * huge)]),
                         [segment(0, huge, 'a'), segment(2 * huge, 3 * huge, 'a')])
        segments = [segment(i * huge, i * huge + 1, i) for i in range(200)]
        operations = [operation('assign', -i - 1, -i, value=i) for i in range(200)]
        result = edit_intervals(segments, operations)
        self.assertEqual(len(result), 399)  # value 0 coalesces across coordinate 0
        self.assertEqual(result[0], segment(-200, -199, 199))
        self.assertEqual(result[-1], segments[-1])


if __name__ == '__main__':
    unittest.main()
