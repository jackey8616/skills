"""Regressions for ordered batch matching and independent result dictionaries."""
import unittest
from mini_regex import PatternError, search_many


class Batch(unittest.TestCase):
    def test_order_duplicates_and_offsets(self):
        texts = ['zaaz', 'b', 'a', 'zaaz', 'ba']
        expected = [{'span': (1, 3), 'groups': ((1, 3), (3, 3))}, None,
                    {'span': (0, 1), 'groups': ((0, 1), (1, 1))},
                    {'span': (1, 3), 'groups': ((1, 3), (3, 3))},
                    {'span': (1, 2), 'groups': ((1, 2), (2, 2))}]
        self.assertEqual(search_many('(a|aa)(a?)', texts), expected)
        self.assertEqual(texts, ['zaaz', 'b', 'a', 'zaaz', 'ba'])

    def test_empty_matches_and_unmatched_groups(self):
        self.assertEqual(search_many('', ['', 'x', '🙂']),
                         [{'span': (0, 0), 'groups': ()}] * 3)
        self.assertEqual(search_many('(a)?', ['', 'x', 'a']),
                         [{'span': (0, 0), 'groups': (None,)},
                          {'span': (0, 0), 'groups': (None,)},
                          {'span': (0, 1), 'groups': ((0, 1),)}])
        self.assertEqual(search_many('(a?)?', ['', 'x']),
                         [{'span': (0, 0), 'groups': ((0, 0),)}] * 2)

    def test_regex_rules_unicode_and_reset(self):
        self.assertEqual(search_many('(🙂)(.)', ['x🙂é', '🙂\n', '🙂', 'x']),
                         [{'span': (1, 3), 'groups': ((1, 2), (2, 3))},
                          {'span': (0, 2), 'groups': ((0, 1), (1, 2))}, None, None])
        self.assertEqual(search_many('((a)?b)+', ['abb', 'xabb']),
                         [{'span': (0, 3), 'groups': ((2, 3), None)},
                          {'span': (1, 4), 'groups': ((3, 4), None)}])
        self.assertEqual(search_many(r'a\+', ['xa+', 'aa', 'a+']),
                         [{'span': (1, 3), 'groups': ()}, None,
                          {'span': (0, 2), 'groups': ()}])

    def test_results_and_calls_are_independent(self):
        texts = ['a', 'a', 'b']
        first = search_many('(a)', texts)
        second = search_many('(a)', texts)
        self.assertEqual(len({id(first), id(second), id(texts)}), 3)
        self.assertEqual(len({id(first[0]), id(first[1]), id(second[0]), id(second[1])}), 4)
        first[0]['span'] = (9, 10)
        first[0]['groups'] = ()
        self.assertEqual(first[1], {'span': (0, 1), 'groups': ((0, 1),)})
        self.assertEqual(second[:2], [{'span': (0, 1), 'groups': ((0, 1),)}] * 2)
        first.append(None)
        self.assertEqual(len(second), 3)
        self.assertEqual(texts, ['a', 'a', 'b'])

    def test_outer_types_and_invalid_late_item(self):
        for pattern, texts in [(None, []), (1, []), ([], []), ('a', None),
                               ('a', 'a'), ('a', ('a',)), ('a', {}),
                               ('a', ['a', 1]), ('a', [None]), ('a', ['a', []])]:
            before = list(texts) if isinstance(texts, list) else texts
            with self.subTest(pattern=pattern, texts=texts), self.assertRaises(PatternError):
                search_many(pattern, texts)
            self.assertEqual(texts, before)

    def test_empty_batches_still_validate_complete_pattern(self):
        empty = []
        first, second = search_many('a', empty), search_many('', empty)
        self.assertEqual((first, second), ([], []))
        self.assertEqual(len({id(first), id(second), id(empty)}), 3)
        for pattern in ('a|(', '(a?)*', 'a**', '\\', ')'):
            for texts in ([], ['a'], ['', 'a']):
                before = list(texts)
                with self.subTest(pattern=pattern, texts=texts), self.assertRaises(PatternError):
                    search_many(pattern, texts)
                self.assertEqual(texts, before)

    def test_subclasses_and_full_bounds(self):
        class Text(str):
            pass
        class Texts(list):
            pass
        source = Texts([Text('za'), Text('a'), Text('b')])
        self.assertEqual(search_many(Text('(a)'), source),
                         [{'span': (1, 2), 'groups': ((1, 2),)},
                          {'span': (0, 1), 'groups': ((0, 1),)}, None])
        self.assertEqual(source, ['za', 'a', 'b'])
        self.assertEqual(search_many('a' * 256, ['a' * 64] * 12), [None] * 12)
        result = search_many('(a+)', ['a' * 64] * 12)
        self.assertEqual(result, [{'span': (0, 64), 'groups': ((0, 64),)}] * 12)
        self.assertEqual(len({id(item) for item in result}), 12)


    def test_deep_valid_patterns_with_empty_and_nonempty_batches(self):
        pattern = '(' * 128 + ')' * 128
        self.assertEqual(search_many(pattern, []), [])
        self.assertEqual(search_many(pattern, ['', 'x']),
                         [{'span': (0, 0), 'groups': ((0, 0),) * 128}] * 2)
        pattern = '(' * 127 + 'a' + ')' * 127
        self.assertEqual(search_many(pattern, ['za', 'x']),
                         [{'span': (1, 2), 'groups': ((1, 2),) * 127}, None])

if __name__ == '__main__':
    unittest.main()
