"""Independent examples and exhaustive small language checks."""
import itertools
import re
import unittest
from mini_regex import PatternError, search


class Contract(unittest.TestCase):
    def test_capture_precedence(self):
        examples = [
            ('a|aa', 'zaaz', (1, 3), ()),
            ('(a|aa)(a?)', 'aa', (0, 2), ((0, 2), (2, 2))),
            ('(a?)(a?)', 'a', (0, 1), ((0, 1), (1, 1))),
            ('((a)|a)', 'a', (0, 1), ((0, 1), (0, 1))),
            ('(a|(a))', 'a', (0, 1), ((0, 1), (0, 1))),
            ('(a|aa)+', 'aaaa', (0, 4), ((2, 4),)),
            ('((a|aa)+)', 'aaaa', (0, 4), ((0, 4), (2, 4))),
            ('((a)|(aa))+', 'aaaa', (0, 4), ((2, 4), None, (2, 4))),
            ('(a*)a*', 'aaaa', (0, 4), ((0, 4),)),
            ('a*(a*)', 'aaaa', (0, 4), ((0, 4),)),
            ('((aa|a)+)b*(a)b*', 'aaaba', (0, 5), ((0, 3), (1, 3), (4, 5))),
            ('(a?)?', '', (0, 0), ((0, 0),)),
            ('((a?)?)?', '', (0, 0), ((0, 0), (0, 0))),
            ('()', 'x', (0, 0), ((0, 0),)),
            ('(())', '', (0, 0), ((0, 0), (0, 0))),
            ('(a)?b', 'b', (0, 1), (None,)),
            ('(|a)', 'b', (0, 0), ((0, 0),)),
            ('a|', 'ba', (0, 0), ()),
            ('(🙂)(.)', 'x🙂é', (1, 3), ((1, 2), (2, 3))),
            ('(.+)', 'a\nb', (0, 3), ((0, 3),)),
            ('a\\+', 'za+z', (1, 3), ()),
            ('\\n', '\nn', (1, 2), ()),
            ('[a]', '[a]', (0, 3), ()),
            ('^a$', '^a$', (0, 3), ()),
            ('\\(a\\)', '(a)', (0, 3), ()),
            ('\\\\', 'x\\', (1, 2), ()),
        ]
        for pattern, text, span, groups in examples:
            with self.subTest(pattern=pattern, text=text):
                self.assertEqual(search(pattern, text), {'span': span, 'groups': groups})

    def test_last_iteration_resets_nested_groups(self):
        examples = [
            ('(a(b)?)+', 'aba', ((2, 3), None)),
            ('(((a))?b)+', 'bb', ((1, 2), None, None)),
            ('((a)|(b))*', 'ab', ((1, 2), None, (1, 2))),
            ('((a)?b)+', 'abb', ((2, 3), None)),
            ('(x)((a)?b)+', 'xabb', ((0, 1), (3, 4), None)),
            ('((a)?b)+', 'bab', ((1, 3), (1, 2))),
            ('((a)b|b)+', 'abb', ((2, 3), None)),
        ]
        for pattern, text, groups in examples:
            with self.subTest(pattern=pattern):
                self.assertEqual(search(pattern, text), {'span': (0, len(text)), 'groups': groups})

    def test_invalid_patterns_before_search(self):
        patterns = ['\\', '(', ')', 'a)', '(a', '*a', '+', '?', 'a**', 'a+?',
                    'a??', '()*', '()+', '(a?)*', '(a|)*', '((|a)b?)+',
                    'a|(', 'a|()', '(a*)+', '((a?)?)*']
        # a|() is valid; it checks that the positive control is not confused
        # with the neighboring malformed alternative.
        patterns.remove('a|()')
        self.assertEqual(search('a|()', 'a'), {'span': (0, 1), 'groups': (None,)})
        for pattern in patterns:
            for text in ('', 'a', 'anything'):
                with self.subTest(pattern=pattern, text=text):
                    with self.assertRaises(PatternError):
                        search(pattern, text)

    def test_small_language_spans(self):
        # Python's fullmatch recognizes this restricted language. Enumerating
        # every substring independently supplies earliest/longest spans,
        # without adopting Python's ordered-alternative capture semantics.
        patterns = ['a', 'ab|ba', 'a|aa', '(a|b)*', 'a?b+', '(ab|a)+',
                    'a*b*', '(a?b)+', '((a|)b)+', '(ab)?', '(a|b)?a',
                    'a(b|ab)*', '(a|aa)+', '.*b', 'a|', '()?', '(a?)?']
        for length in range(5):
            for letters in itertools.product('ab', repeat=length):
                text = ''.join(letters)
                for pattern in patterns:
                    expected = None
                    for start in range(len(text) + 1):
                        ends = [end for end in range(start, len(text) + 1)
                                if re.fullmatch(pattern, text[start:end], re.DOTALL)]
                        if ends:
                            expected = (start, max(ends))
                            break
                    with self.subTest(pattern=pattern, text=text):
                        actual = search(pattern, text)
                        self.assertEqual(None if actual is None else actual['span'], expected)

    def test_repeated_capture_lengths(self):
        for length in range(1, 10):
            for prefix in ('', 'z'):
                text = prefix + 'a' * length + 'z'
                start, end = len(prefix), len(prefix) + length
                self.assertEqual(search('(a|aa)+', text),
                                 {'span': (start, end), 'groups': ((end - min(2, length), end),)})


    def test_full_bound_nested_groups(self):
        for depth in (64, 127, 128):
            pattern = '(' * depth + ')' * depth
            for text in ('', 'x'):
                self.assertEqual(search(pattern, text),
                                 {'span': (0, 0), 'groups': ((0, 0),) * depth})
        pattern = '(' * 127 + 'a' + ')' * 127
        self.assertEqual(search(pattern, 'za'),
                         {'span': (1, 2), 'groups': ((1, 2),) * 127})

    def test_capture_start_after_length(self):
        self.assertEqual(search('a*(a)a*', 'aaa'),
                         {'span': (0, 3), 'groups': ((0, 1),)})

    def test_capture_length_before_start(self):
        self.assertEqual(search('a*(a|bb).*', 'abb'),
                         {'span': (0, 3), 'groups': ((1, 3),)})

    def test_group_number_before_total_participation(self):
        self.assertEqual(search('(a)|(a)()', 'a'),
                         {'span': (0, 1), 'groups': ((0, 1), None, None)})

if __name__ == '__main__':
    unittest.main()
