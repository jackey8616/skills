"""Contract examples for atomic application of the specified diff subset."""
import unittest
from unified_diff import PatchError, apply_diff


def section(old, new, hunks):
    before = '/dev/null' if old is None else 'a/' + old
    after = '/dev/null' if new is None else 'b/' + new
    return '--- ' + before + '\n+++ ' + after + '\n' + hunks


MARK = '\\ No newline at end of file\n'


class Contract(unittest.TestCase):
    def test_successes(self):
        cases = [
            ({'a': 'a\nb\nc\nd\ne\n'}, section('a', 'a', '@@ -2 +2 @@ one\n-b\n+B\n@@ -4 +4 @@ two\n-d\n+D\n'), {'a': 'a\nB\nc\nD\ne\n'}),
            ({'a': 'a\nb\n'}, section('a', 'a', '@@ -1,0 +2 @@\n+x\n@@ -1,0 +3 @@\n+y\n'), {'a': 'a\nx\ny\nb\n'}),
            ({'a': 'a\nb\nc\n'}, section('a', 'a', '@@ -1,2 +1,3 @@\n a\n+x\n b\n@@ -3 +4 @@\n-c\n+C\n'), {'a': 'a\nx\nb\nC\n'}),
            ({}, section(None, 'dir/new file', '@@ -0,0 +1,2 @@\n+a\n+b\n'), {'dir/new file': 'a\nb\n'}),
            ({}, section(None, 'empty', '@@ -0,0 +0,0 @@\n'), {'empty': ''}),
            ({'a': 'a\nb\n'}, section('a', None, '@@ -1,2 +0,0 @@\n-a\n-b\n'), {}),
            ({'a': ''}, section('a', None, '@@ -0,0 +0,0 @@\n'), {}),
            ({'a': 'a'}, section('a', 'a', '@@ -1 +1 @@\n-a\n' + MARK + '+b\n' + MARK), {'a': 'b'}),
            ({'a': 'a'}, section('a', 'a', '@@ -1 +1 @@\n a\n' + MARK), {'a': 'a'}),
            ({'a': 'a'}, section('a', 'a', '@@ -1 +1 @@\n-a\n' + MARK + '+b\n'), {'a': 'b\n'}),
            ({'a': 'a\r\nb\r\n'}, section('a', 'a', '@@ -1,2 +1,2 @@\n a\r\n-b\r\n+B\r\n'), {'a': 'a\r\nB\r\n'}),
            ({'a': '-- a/fake\n++ b/fake\n'}, section('a', 'a', '@@ -1,2 +1 @@\n--- a/fake\n-++ b/fake\n+@@ label\n'), {'a': '@@ label\n'}),
            ({'a': 'a\n'}, section('a', 'a', '@@ -0,0 +1 @@\n+first\n@@ -1,0 +3 @@\n+last\n'), {'a': 'first\na\nlast\n'}),
            ({'a': 'a\nb\n'}, section('a', 'a', '@@ -1 +0,0 @@\n-a\n'), {'a': 'b\n'}),
            ({'a': 'a\nb\n'}, section('a', 'a', '@@ -2 +1,0 @@\n-b\n'), {'a': 'a\n'}),
            ({'a': 'a\n'}, section('a', None, '@@ -1 +0,0 @@\n-a\n') + section(None, 'a', '@@ -0,0 +1 @@\n+b\n'), {'a': 'b\n'}),
            ({'a': 'a\n', 'b': 'b\n'}, section('a', 'a', '@@ -1 +1 @@\n-a\n+A\n') + section('b', 'b', '@@ -1 +1 @@\n-b\n+B\n'), {'a': 'A\n', 'b': 'B\n'}),
        ]
        for source, patch, expected in cases:
            with self.subTest(patch=patch):
                before = dict(source)
                result = apply_diff(source, patch)
                self.assertEqual(result, expected)
                self.assertEqual(source, before)
                self.assertIsNot(result, source)

    def test_invalid_patches_are_atomic(self):
        source = {'a': 'a\nb\n', 'untouched': 'u\n'}
        bodies = [
            '', '@@ -1 +1 @@\n-wrong\n+x\n',
            '@@ -1 +2 @@\n-a\n+x\n', '@@ -0 +1 @@\n-a\n+x\n',
            '@@ -1 +0 @@\n-a\n+x\n', '@@ -3 +3 @@\n-x\n+y\n',
            '@@ -3,0 +4 @@\n+x\n', '@@ -1,2 +1 @@\n-a\n+x\n',
            '@@ -1 +1 @@\n-a\n+x\n+y\n', '@@ -1 +1 @@\n?bad\n',
            '@@ -1 +1 @@\n' + MARK + '-a\n+x\n',
            '@@ -1 +1 @@\n-a\n+x\n' + MARK,
            '@@ -1 +1 @@\n-a\n' + MARK + '+x\n',
            '@@ -1 +1 @@\n-a\n+x\n' + MARK + MARK,
            '@@ -1 +1 @@\n-a\n+x\n@@ -1 +1 @@\n-a\n+y\n',
            '@@ -2 +2 @@\n-b\n+B\n@@ -1 +1 @@\n-a\n+A\n',
            '@@ -1,+1 +1 @@\n-a\n+x\n', '@@ -١ +1 @@\n-a\n+x\n',
            '@@ -1 +1 @@@\n-a\n+x\n',
            '@@ -1 +1 @@\n-a\n+x\n@@ -2 +1 @@\n-b\n+y\n',
            '@@ -1 +1 @@\n-a\n+x\nrandom\n',
        ]
        patches = [section('a', 'a', body) for body in bodies]
        patches += [section('a', 'b', '@@ -1 +1 @@\n-a\n+x\n'),
                    section(None, None, '@@ -0,0 +0,0 @@\n'),
                    section(None, 'a', '@@ -0,0 +1 @@\n+x\n'),
                    section('missing', 'missing', '@@ -0,0 +1 @@\n+x\n'),
                    section('a', None, '@@ -1 +0,0 @@\n-a\n'),
                    section(None, 'new', '@@ -1 +1 @@\n-x\n+y\n'),
                    '--- a/a\n', '+++ b/a\n--- a/a\n',
                    section('a', 'a', '@@ -1 +1 @@\n-a\n+x'),
                    section('a', 'a', '@@ -1 +1 @@\n-a\n+x\n') + '\n']
        for name in ['', '/absolute', '../a', './a', 'dir/../a', 'dir//a', 'a/', 'a\\b', 'a\x00b', 'a\tb']:
            patches.append(section(None, name, '@@ -0,0 +1 @@\n+x\n'))
        prefix = section('untouched', 'untouched', '@@ -1 +1 @@\n-u\n+changed\n')
        for patch in patches:
            for preceding in ['', prefix]:
                with self.subTest(patch=patch, preceding=bool(preceding)):
                    original = dict(source)
                    with self.assertRaises(PatchError):
                        apply_diff(source, preceding + patch)
                    self.assertEqual(source, original)

    def test_nonfinal_missing_newline(self):
        for source, body in [
            ('a', '@@ -1 +1,2 @@\n a\n' + MARK + '+b\n'),
            ('a\n', '@@ -1 +1,2 @@\n-a\n+x\n' + MARK + '+y\n'),
            ('a', '@@ -1,0 +2 @@\n+b\n'),
        ]:
            with self.subTest(body=body):
                with self.assertRaises(PatchError):
                    apply_diff({'a': source}, section('a', 'a', body))


if __name__ == '__main__':
    unittest.main()
