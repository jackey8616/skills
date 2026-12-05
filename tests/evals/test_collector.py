"""Disk evidence and native scaffold instrumentation: no model calls."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eval_runner import collector, native_evidence, structured_judge, judge
from eval_runner.core import discover

REPO = Path(__file__).resolve().parents[2]


class CollectorTests(unittest.TestCase):
    def test_existing_content_changes_ignored_files_and_links_are_observed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); project = root / 'project'; project.mkdir()
            (project / 'old').write_text('old')
            (project / 'gone').write_text('delete')
            (project / 'link').symlink_to('old')
            before = collector.capture(project)
            (project / 'old').write_text('new')
            (project / 'gone').unlink()
            (project / '.ignored').write_text('new')
            (project / 'link').unlink(); (project / 'link').symlink_to('.ignored')
            artifacts = collector.collect(project, before, None, root / 'out')
            state = artifacts[0]['text']
            self.assertIn('Created: [".ignored"]', state)
            self.assertIn('Deleted: ["gone"]', state)
            self.assertIn('Changed: ["link", "old"]', state)

    def test_real_post_check_runs_on_copy_and_retains_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); project = root / 'project'; project.mkdir()
            (project / 'keep').write_text('original')
            script = root / 'post-check.sh'
            script.write_text('echo changed > keep\necho "bad check"\nexit 7\n')
            before = collector.capture(project)
            artifacts = collector.collect(project, before, script, root / 'out')
            self.assertEqual(collector.capture(project), before)
            report = next(a for a in artifacts if a['path'] == 'post-check.md')
            self.assertIn('Exit: 7', report['text']); self.assertIn('bad check', report['text'])
            self.assertEqual(report['sha256'], collector.digest(report['text'].encode()))

    def test_post_check_cannot_follow_a_link_back_to_the_original(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); project = root / 'project'; project.mkdir()
            target = root / 'outside'; target.write_text('unchanged')
            (project / 'link').symlink_to(target)
            script = root / 'post-check.sh'; script.write_text('echo changed > link\n')
            before = collector.capture(project)
            with self.assertRaisesRegex(ValueError, 'escaping link'):
                collector.collect(project, before, script, root / 'out')
            self.assertEqual(target.read_text(), 'unchanged')

    def test_baseline_records_actual_head_and_does_not_overwrite_it(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); project = root / 'project'; project.mkdir()
            def git(*args):
                return subprocess.check_output(['git', '-C', str(project), *args], text=True).strip()
            git('init', '-q'); git('config', 'user.name', 'Fixture'); git('config', 'user.email', 'fixture@example.test')
            (project / 'file').write_text('first'); git('add', '.'); git('commit', '-qm', 'first')
            head = git('rev-parse', 'HEAD')
            baseline = collector.save_before(project, root / 'baselines')
            with self.assertRaises(FileExistsError):
                collector.save_before(project, root / 'baselines')
            before = json.loads(baseline.read_text())
            (project / 'file').write_text('second'); git('commit', '-qam', 'second')
            state = collector.collect(project, before, None, root / 'out')[0]['text']
            self.assertIn('HEAD before: ' + head, state)
            self.assertIn('HEAD after: ' + git('rev-parse', 'HEAD'), state)
            self.assertNotEqual(before['git']['head'], git('rev-parse', 'HEAD'))

    def test_porcelain_status_preserves_staged_and_unstaged_columns(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve(); project = root / 'project'; project.mkdir()
            def git(*args):
                return subprocess.check_output(['git', '-C', str(project), *args], text=True)
            git('init', '-q'); git('config', 'user.name', 'Fixture'); git('config', 'user.email', 'fixture@example.test')
            for name in ('a', 'b'):
                (project / name).write_text('before\n')
            git('add', '.'); git('-c', 'commit.gpgsign=false', 'commit', '-qm', 'initial')
            before = collector.capture(project)
            for name in ('a', 'b', 'c'):
                (project / name).write_text('after\n')
            git('add', 'b')
            expected = ' M a\nM  b\n?? c'
            self.assertEqual(git('status', '--porcelain', '--ignored').rstrip('\n'), expected)
            self.assertEqual(collector.capture(project)['git']['status'], expected)
            artifact = collector.collect(project, before, None, root / 'out')[0]
            source = structured_judge.artifact_source(artifact, 'E1')
            self.assertIn('status:\n' + expected + '\n', source['text'])
            structured_judge.parse(json.dumps({'reason': 'a is unstaged, b staged and c untracked.',
                'citations': [{'source_id': 'E1', 'quote': expected}], 'verdict': 'PASS'}), [source])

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
            copy, observed = native_evidence.project_copy([{'type': 'system', 'subtype': 'init', 'cwd': str(project)}], root, 1)
            self.assertEqual(observed, before)
            self.assertEqual((copy / 'changed').read_text(), 'agent output')
            self.assertNotIn('changed', before['files'])
            instrument = json.loads((root / 'instrumentation.json').read_text())
            self.assertEqual(instrument['scaffold_sha256'], collector.digest(fixture.encode()))
            self.assertEqual((directory / 'place-files.sh').read_text(), fixture)
            state = collector.collect(copy, before, None, root / 'collected', relocated=True)[0]['text']
            self.assertIn('Created: ["changed"]', state)
            recorded = json.loads((root / 'collected/after.json').read_text())
            self.assertEqual(recorded['git']['worktrees'], before['git']['worktrees'])

    def test_v2_cites_json_fields_but_rejects_wrong_source_or_invented_text(self):
        trace = json.dumps({'message': {'content': [{'name': 'Skill', 'input': {'skill': 'cold-read'}}]}})
        supplied = structured_judge.sources('trace', trace, 'evidence-v2')
        def response(quote, source='E1'):
            return json.dumps({'reason': 'criterion evidence', 'citations': [{'source_id': source, 'quote': quote}], 'verdict': 'PASS'})
        structured_judge.parse(response('"skill": "cold-read"'), supplied)
        structured_judge.parse(response('cold-read'), supplied)
        for quote, source in [('"skill": "other"', 'E1'), ('cold-read', 'E2'), ('E1', 'E1')]:
            with self.assertRaises(ValueError):
                structured_judge.parse(response(quote, source), supplied)
        with self.assertRaises(ValueError):
            structured_judge.parse(response('"skill": "cold-read"'), structured_judge.sources('trace', trace))

    def test_collector_sources_are_separate_and_digest_checked(self):
        artifact = {'path': 'post-check.md', 'text': 'Exit: 7', 'sha256': collector.digest(b'Exit: 7')}
        calls = []
        def transport(text):
            calls.append(text)
            return {'text': json.dumps({'reason': 'Post-check failed.', 'citations': [{'source_id': 'E2', 'quote': 'Exit: 7'}], 'verdict': 'FAIL'})}
        transport.profile = judge.profile('claude-cli', 'evidence-v2')
        result = structured_judge.grade('Check passes.', 'trace', '{"type":"assistant","text":"claim"}',
                                       transport, scoring='evidence-v2', artifacts=[artifact])
        self.assertFalse(result['passed'])
        self.assertEqual(result['sources'][1]['kind'], 'collector_artifact')
        self.assertIn('SOURCE E2 (collector_artifact) path=post-check.md\nExit: 7', calls[0])
        calls.clear(); artifact['text'] = 'Exit: 0'
        result = structured_judge.grade('Check passes.', 'trace', '{"type":"assistant"}',
                                       transport, scoring='evidence-v2', artifacts=[artifact])
        self.assertIsNone(result['passed']); self.assertEqual(calls, [])

    def test_git_state_rendering_preserves_capture_and_exposes_exact_multiline_values(self):
        text = '# Project state after the run\nGit after: ' + json.dumps({'status': 'M calc.py\n M test_calc.py', 'head': 'abc'}) + '\n'
        artifact = {'path': 'repo-state.md', 'text': text, 'sha256': collector.digest(text.encode())}
        source = structured_judge.artifact_source(artifact, 'E2')
        self.assertEqual(source['capture'], artifact)
        self.assertEqual(source['rendering'], 'decoded-git-fields-v1')
        self.assertIn('status:\nM calc.py\n M test_calc.py\n', source['text'])
        self.assertEqual(source['sha256'], collector.digest(source['text'].encode()))
        verdict = {'reason': 'The files are uncommitted.', 'citations': [{'source_id': 'E2', 'quote': 'M calc.py\n M test_calc.py'}], 'verdict': 'PASS'}
        structured_judge.parse(json.dumps(verdict), [source])
        verdict['citations'][0]['quote'] = 'M invented.py'
        with self.assertRaises(ValueError):
            structured_judge.parse(json.dumps(verdict), [source])
        self.assertEqual(artifact['text'], text)

    def test_native_rescoring_retains_original_failures_and_deterministic_results(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve(); project = root / 'kept/home/cwd'; project.mkdir(parents=True)
            collector.save_before(project, root / 'baselines')
            trace = root / 'trace.jsonl'
            trace.write_text('\n'.join(json.dumps(e) for e in [
                {'type': 'system', 'subtype': 'init', 'cwd': str(project)},
                {'type': 'result', 'subtype': 'success', 'is_error': False, 'stop_reason': 'end_turn', 'result': 'answer'}]))
            graders = [{'name': 'semantic', 'text': 'Says answer.', 'config': {'type': 'llm', 'focus': 'last_message'}},
                       {'name': 'deterministic', 'text': '', 'config': {'type': 'regex', 'target': 'last_message', 'pattern': 'missing'}}]
            original = {'execution_model': 'claude-opus-5-5', 'trace_copy': str(trace), 'native': {'error': None},
                        'judgments': [{**g, 'status': 'evaluated', 'passed': False} for g in graders]}
            def transport(text):
                return {'text': json.dumps({'reason': 'It says answer.', 'citations': [{'source_id': 'E1', 'quote': 'answer'}], 'verdict': 'PASS'})}
            with patch('eval_runner.native_evidence.CLIJudge', return_value=transport):
                result = native_evidence.score({'graders': graders, 'prompt': 'Answer.', 'path': root}, root, [original], 'claude-cli')[0]
            self.assertTrue(result['judgments'][0]['passed'])
            self.assertFalse(result['judgments'][1]['passed'])
            self.assertEqual(result['status'], 'failed')
            self.assertEqual(result['native_normalized'], original)
            self.assertTrue(all(g['passed'] is False for g in original['judgments']))


if __name__ == '__main__':
    unittest.main()
