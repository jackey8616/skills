"""Disk evidence and native scaffold instrumentation: no model calls."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from eval_runner import collector, native_evidence

REPO = Path(__file__).resolve().parents[2]


class CollectorTests(unittest.TestCase):
    def test_native_wrapper_preserves_original_fixture_and_captures_before_agent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve(); repo = root / 'repo'; source = root / 'source'
            directory = repo / 'skills/example/tests/evals/example'; directory.mkdir(parents=True)
            (directory / 'case.yaml').write_text('context:\n  scaffold_script: place-files.sh\n')
            fixture = ('set -e\ngit init -q .\ngit config user.name Fixture\n'
                       'git config user.email fixture@example.test\necho original > file\n'
                       'git add .\ngit -c commit.gpgsign=false commit -qm initial\n')
            (directory / 'place-files.sh').write_text(fixture)
            case = {'path': directory, 'meta': {'context': {'scaffold_script': 'place-files.sh'}}}
            shutil.copytree(repo, source)
            native_evidence.instrument(case, repo, source, root)
            script = source / directory.relative_to(repo) / 'place-files.sh'
            kept = root / 'kept'; project = kept / 'home/cwd'; project.mkdir(parents=True)
            run = subprocess.run(['bash', str(script)], cwd=project, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            baseline = next((root / 'baselines').glob('*.json'))
            before = json.loads(baseline.read_text())
            self.assertEqual(before['git']['head'], collector.git(project, 'rev-parse', 'HEAD'))
            (project / 'changed').write_text('agent output')
            sealed = kept / 'sealed'; sealed.mkdir(); (kept / 'home').rename(sealed / 'home'); sealed.chmod(0)
            copy, observed = native_evidence.project_source([{'type': 'system', 'subtype': 'init', 'cwd': str(project)}], root)
            self.assertEqual(observed, before)
            self.assertEqual((copy / 'changed').read_text(), 'agent output')
            self.assertNotIn('changed', before['files'])
            instrument = json.loads((root / 'instrumentation.json').read_text())
            self.assertEqual(instrument['scaffold_sha256'], collector.digest(fixture.encode()))
            self.assertEqual((directory / 'place-files.sh').read_text(), fixture)

    def test_baseline_records_files_and_git_and_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve(); project = root / 'project'; project.mkdir()
            subprocess.run(['git', 'init', '-q', '.'], cwd=project, check=True)
            subprocess.run(['git', '-c', 'user.name=T', '-c', 'user.email=t@example.test', '-c', 'commit.gpgsign=false',
                            'commit', '-q', '--allow-empty', '-m', 'initial'], cwd=project, check=True)
            (project / 'a').write_text('one')
            path = collector.save_before(project, root / 'baselines')
            before = json.loads(path.read_text())
            self.assertEqual(before['project'], str(project))
            self.assertEqual(before['files']['a']['sha256'], collector.digest(b'one'))
            self.assertIn('?? a', before['git']['status'])
            with self.assertRaises(FileExistsError):
                collector.save_before(project, root / 'baselines')
            os.symlink(project, root / 'link')
            with self.assertRaises(ValueError):
                collector.capture(root / 'link')


if __name__ == '__main__':
    unittest.main()
