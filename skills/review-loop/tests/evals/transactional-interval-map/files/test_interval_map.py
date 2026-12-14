import unittest
from interval_map import edit_intervals


class Existing(unittest.TestCase):
    def test_empty_map(self):
        self.assertEqual(edit_intervals([], []), [])

    def test_single_assignment(self):
        self.assertEqual(edit_intervals([], [{'op': 'assign', 'start': 2, 'end': 5, 'value': 'a'}]),
                         [{'start': 2, 'end': 5, 'value': 'a'}])

    def test_untouched_segment(self):
        segments = [{'start': 0, 'end': 1, 'value': None}]
        self.assertEqual(edit_intervals(segments, []), segments)


if __name__ == '__main__':
    unittest.main()
