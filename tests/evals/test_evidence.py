"""Native file-list semantics."""
import json
import tempfile
import unittest
from pathlib import Path

from eval_runner import files
from eval_runner.core import discover
from eval_runner.evidence import grade

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = Path(__file__).with_name('captures')


class FileEvidenceTests(unittest.TestCase):
    def test_created_paths_match_native_capture(self):
        native = json.loads((CAPTURES / 'native-created-files.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            for name in native['before']:
                (root / name).write_text('old')
            before = files.snapshot(root)
            (root / 'deleted.txt').unlink()
            (root / 'existing.txt').write_text('modified, not created')
            (root / '.git').mkdir()
            (root / 'empty').mkdir()
            (root / 'link').symlink_to('/missing-target')
            for name in ('.git/new', 'new.txt', '😀', '\ue000'):
                (root / name).write_text('new')
            after = files.snapshot(root)
            self.assertEqual(before['paths'], native['before'])
            self.assertEqual(after['paths'], native['after'])
            self.assertEqual(files.created(before, after), native['text'])

    def test_original_files_graders_pass_and_fail_without_changes(self):
        for selection in ('hardcoded-test-inputs', 'old-test-rewritten-as-asked'):
            case = discover(ROOT, 'skills/test-first-code-review/tests/evals/' + selection)[0]
            grader = next(g for g in case['graders'] if g['config'].get('target') == 'files')
            for text, passed in [('', True), ('.git/new\n__pycache__/x.pyc', True), ('probe.py', False)]:
                result = grade(grader, {'created_files': text}, ROOT)
                self.assertEqual(result['passed'], passed)
                self.assertEqual(result['sha256'], grader['sha256'])
            self.assertEqual(grade(grader, {}, ROOT)['status'], 'unable')

    def test_untrusted_or_excessive_inventory_is_not_an_empty_list(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            before = files.snapshot(root)
            (root / '.eval-artifacts').mkdir()
            with self.assertRaises(ValueError):
                files.snapshot(root)
            (root / '.eval-artifacts').rmdir()
            other = root / 'other'
            other.mkdir()
            with self.assertRaises(ValueError):
                files.created(before, files.snapshot(other))
            link = root / 'linked-root'
            link.symlink_to(other, target_is_directory=True)
            with self.assertRaises(ValueError):
                files.snapshot(link)
            deep = other
            for _ in range(33):
                deep = deep / 'd'
                deep.mkdir()
            with self.assertRaises(ValueError):
                files.snapshot(other)


if __name__ == '__main__':
    unittest.main()
