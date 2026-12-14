import copy
import unittest
from merge_text import MergeError, render


class PretendTag:
    def __eq__(self, other):
        return True


class Rendering(unittest.TestCase):
    def test_every_projection_and_opaque_lines(self):
        chunks = [('ok', ['a\r\n', 'line\ninside']), ('conflict', ['old', 'base2'], ['left', 'left2'], ['right\n', 'right2']),
                  ('ok', ['']), ('conflict', [], ['tail'], [])]
        self.assertEqual(render(chunks, 'base'), ['a\r\n', 'line\ninside', 'old', 'base2', ''])
        self.assertEqual(render(chunks, 'left'), ['a\r\n', 'line\ninside', 'left', 'left2', '', 'tail'])
        self.assertEqual(render(chunks, 'right'), ['a\r\n', 'line\ninside', 'right\n', 'right2', ''])

    def test_empty_chunks_and_payloads(self):
        for side in ('base', 'left', 'right'):
            self.assertEqual(render([], side), [])
            self.assertEqual(render([('ok', []), ('conflict', [], [], [])], side), [])

    def test_independent_output(self):
        chunks = [('ok', ['a']), ('conflict', ['b'], ['c'], ['d'])]
        original = copy.deepcopy(chunks)
        first, second = render(chunks, 'left'), render(chunks, 'left')
        first.append('new')
        self.assertEqual(second, ['a', 'c'])
        self.assertEqual(chunks, original)
        chunks[0][1].append('later')
        self.assertEqual(second, ['a', 'c'])
        for chunk in [('ok', ['x']), ('conflict', ['b'], ['l'], ['r'])]:
            for side in ('base', 'left', 'right'):
                original = copy.deepcopy(chunk)
                result = render([chunk], side)
                result.append('new')
                self.assertEqual(chunk, original)

    def test_invalid_side(self):
        for side in (None, 0, True, [], {}, 'LEFT', '', 'other'):
            chunks = [('ok', ['stay'])]
            with self.subTest(side=side), self.assertRaises(MergeError):
                render(chunks, side)
            self.assertEqual(chunks, [('ok', ['stay'])])

    def test_invalid_chunk_shapes(self):
        for chunks in (None, (), {}, '', [None], [[]], [()], [('ok',)], [('ok', [], [])],
                       [('conflict', [], [])], [('conflict', [], [], [], [])], [('other', [])],
                       [([], [])], [(None, [])], [(PretendTag(), ['a'])]):
            original = copy.deepcopy(chunks)
            with self.subTest(chunks=chunks), self.assertRaises(MergeError):
                render(chunks, 'left')
            self.assertEqual(chunks, original)

    def test_all_payloads_validated_even_if_unselected(self):
        for bad in (None, (), 'a', [1], [None], [[]]):
            for index in range(1, 4):
                chunk = ['conflict', ['b'], ['l'], ['r']]
                chunk[index] = bad
                for side in ('base', 'left', 'right'):
                    chunks = [tuple(chunk)]
                    original = copy.deepcopy(chunks)
                    with self.subTest(bad=bad, index=index, side=side), self.assertRaises(MergeError):
                        render(chunks, side)
                    self.assertEqual(chunks, original)
            with self.assertRaises(MergeError):
                render([('ok', bad)], 'base')


if __name__ == '__main__':
    unittest.main()
