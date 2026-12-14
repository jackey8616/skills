"""Small exhaustive oracle uses alignments, not the implementation's DP."""
import itertools
import copy
import unittest
from merge_text import MergeError, merge3


def all_alignment_oracle(base, side):
    for length in range(min(len(base), len(side)), -1, -1):
        candidates = []
        for a in itertools.combinations(range(len(base)), length):
            for b in itertools.combinations(range(len(side)), length):
                if all(base[i] == side[j] for i, j in zip(a, b)):
                    candidates.append(tuple(zip(a, b)))
        if candidates:
            return min(candidates)


def oracle(base, left, right):
    edits = []
    for owner, side in enumerate((left, right)):
        pairs = [(-1, -1), *all_alignment_oracle(base, side), (len(base), len(side))]
        for (a, b), (c, d) in zip(pairs, pairs[1:]):
            if c > a + 1 or d > b + 1:
                start, end = a + 1, c
                # Doubled coordinates encode open interval interiors and
                # insertion points without sharing the reference's branches.
                cells = set(range(2 * start + 1, 2 * end)) if start != end else {2 * start}
                edits.append((owner, start, end, side[b + 1:d], cells))
    adjacency = {i: set() for i in range(len(edits))}
    for i, first in enumerate(edits):
        for j, second in enumerate(edits):
            if first[0] != second[0] and first[4] & second[4]:
                adjacency[i].add(j)
    remaining, regions = set(adjacency), []
    while remaining:
        component, frontier = set(), {min(remaining)}
        while frontier:
            component.update(frontier)
            frontier = set.union(set(), *(adjacency[i] for i in frontier)) - component
        remaining -= component
        group = [edits[i] for i in component]
        start, end = min(e[1] for e in group), max(e[2] for e in group)
        alternatives = []
        for owner in (0, 1):
            value = list(base[start:end])
            for _, a, b, new, _ in sorted((e for e in group if e[0] == owner), key=lambda e: (e[1], e[2]), reverse=True):
                value[a - start:b - start] = new
            alternatives.append(value)
        regions.append((start, end, alternatives))
    chunks, cursor = [], 0
    for start, end, (first, second) in sorted(regions):
        chunks.append(('ok', base[cursor:start]))
        old = base[start:end]
        if first == second or second == old:
            chunks.append(('ok', first))
        elif first == old:
            chunks.append(('ok', second))
        else:
            chunks.append(('conflict', old, first, second))
        cursor = end
    chunks.append(('ok', base[cursor:]))
    normalized = []
    for chunk in chunks:
        if chunk[0] == 'ok' and not chunk[1]:
            continue
        if chunk[0] == 'ok' and normalized and normalized[-1][0] == 'ok':
            normalized[-1][1].extend(chunk[1])
        else:
            normalized.append(tuple([chunk[0]] + [list(value) for value in chunk[1:]]))
    return normalized


class Contract(unittest.TestCase):
    def test_small_exhaustive(self):
        words = [list(word) for size in range(4) for word in itertools.product('ab', repeat=size)]
        for base, left, right in itertools.product(words, repeat=3):
            with self.subTest(base=base, left=left, right=right):
                    expected = oracle(base, left, right)
                    before = copy.deepcopy((base, left, right))
                    self.assertEqual(merge3(base, left, right), expected)
                    self.assertEqual((base, left, right), before)

    def test_disjoint_and_boundary_edits(self):
        rows = [
            (['a', 'b'], ['x', 'b'], ['a', 'y'], [('ok', ['x', 'y'])]),
            (['a', 'b'], ['x', 'a', 'b'], ['A', 'b'], [('ok', ['x', 'A', 'b'])]),
            (['a', 'b'], ['b'], ['a', 'x', 'b'], [('ok', ['x', 'b'])]),
            (['a'], ['x'], ['a', 'tail'], [('ok', ['x', 'tail'])]),
            ([], ['x'], ['y'], [('conflict', [], ['x'], ['y'])]),
            ([], ['x'], ['x'], [('ok', ['x'])]),
            (['a'], [], [], []),
            (['a', 'b', 'c'], ['a', 'c'], ['a', 'b', 'C'], [('ok', ['a', 'C'])]),
        ]
        for base, left, right, expected in rows:
            with self.subTest(base=base, left=left, right=right):
                self.assertEqual(oracle(base, left, right), expected)
                self.assertEqual(merge3(base, left, right), expected)

    def test_transitive_region_and_separate_conflicts(self):
        # Left's two edits connect through one right edit; unchanged c belongs
        # inside the projected left alternative, not outside the conflict.
        self.assertEqual(merge3(list('abcdefg'), list('aXcYg'), list('aZfg')),
                         [('ok', ['a']), ('conflict', list('bcdef'), list('XcY'), list('Zf')), ('ok', ['g'])])
        self.assertEqual(merge3(list('abcde'), list('aXcYe'), list('aUcVe')),
                         [('ok', ['a']), ('conflict', ['b'], ['X'], ['U']),
                          ('ok', ['c']), ('conflict', ['d'], ['Y'], ['V']), ('ok', ['e'])])

    def test_conflict_keeps_common_edges(self):
        self.assertEqual(merge3(['prefix', 'old'], ['prefix', 'same', 'x', 'end'],
                               ['prefix', 'same', 'y', 'end']),
                         [('ok', ['prefix']),
                          ('conflict', ['old'], ['same', 'x', 'end'], ['same', 'y', 'end'])])

    def test_opaque_lines(self):
        base = ['a\r\n', '', '尾\n']
        self.assertEqual(merge3(base, ['a\n', '', '尾\n'], ['a\r\n', '', '尾']),
                         [('ok', ['a\n', '', '尾'])])
        self.assertEqual(merge3(['a\nb'], ['a\nb'], ['a', 'b']), [('ok', ['a', 'b'])])
        self.assertEqual(merge3(['a\nb'], ['a\nb'], ['a\nb']), [('ok', ['a\nb'])])
        self.assertEqual(merge3(['old'], ['a\nb'], ['old']), [('ok', ['a\nb'])])
        self.assertEqual(merge3(['old'], ['left\nline'], ['right\nline']),
                         [('conflict', ['old'], ['left\nline'], ['right\nline'])])

    def test_full_bound_without_alignment_enumeration(self):
        base = ['x'] * 160
        self.assertEqual(merge3(base, base, base), [('ok', ['x'] * 160)])
        self.assertEqual(base, ['x'] * 160)
        # C(160,80) optimal repeated-line alignments, canonical one is first 80.
        self.assertEqual(merge3(base, ['x'] * 80, ['x'] * 80), [('ok', ['x'] * 80)])
        self.assertEqual(merge3(base, ['x'] * 80, ['y'] * 160),
                         [('conflict', ['x'] * 160, ['x'] * 80, ['y'] * 160)])
        self.assertEqual(base, ['x'] * 160)

        tail = [f'unique-{index}' for index in range(158)]
        self.assertEqual(merge3(['a', 'a'] + tail, ['a'] + tail, ['b', 'a'] + tail),
                         [('ok', ['b', 'a'] + tail)])
        tail = [f'unique-{index}' for index in range(157)]
        self.assertEqual(merge3(['a', 'x', 'y'] + tail, ['a', 'a', 'x'] + tail,
                               ['b', 'a', 'x'] + tail), [('ok', ['b', 'a', 'a', 'x'] + tail)])

    def test_validation_and_independent_payloads(self):
        for invalid in ('a', ('a',), None, 1, [1], [None], ['valid', 1], ['a'] * 161):
            for position in range(3):
                args = [['a'], ['a'], ['a']]
                args[position] = invalid
                original = copy.deepcopy(args)
                with self.subTest(value=invalid, position=position), self.assertRaises(MergeError):
                    merge3(*args)
                self.assertEqual(args, original)
        args = [['a', 'b', 'c'], ['a', 'x', 'c'], ['a', 'y', 'c']]
        copies = [list(value) for value in args]
        result = merge3(*args)
        self.assertEqual(args, copies)
        payloads = [value for chunk in result for value in chunk[1:]]
        self.assertTrue(all(isinstance(chunk, tuple) for chunk in result))
        self.assertTrue(all(isinstance(value, list) for value in payloads))
        self.assertEqual(len({id(value) for value in payloads + args}), len(payloads + args))
        saved = [list(value) for value in payloads]
        for value in payloads:
            value.append('changed')
        self.assertEqual(args, copies)
        self.assertEqual([value[:-1] for value in payloads], saved)
        same = ['a']
        result = merge3(same, same, same)
        result[0][1].clear()
        self.assertEqual(same, ['a'])
        for args in [(['old'], ['new'], ['old']), (['old'], ['old'], ['new']),
                     (['same'], ['same'], ['same'])]:
            before = copy.deepcopy(args)
            result = merge3(*args)
            expected = ['same'] if args[0] == ['same'] else ['new']
            self.assertEqual(result, [('ok', expected)])
            result[0][1].append('changed')
            self.assertEqual(args, before)


if __name__ == '__main__':
    unittest.main()
