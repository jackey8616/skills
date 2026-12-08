"""Observed native Stop continuations and unchanged selected plugin commands."""
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from eval_runner.app_trace import transform
from eval_runner.codex_app import selected_skills
from eval_runner.core import discover
from eval_runner.plugin_hooks import selected_hooks, install, verify_copies

REPO = Path(__file__).resolve().parents[2]


class HookTests(unittest.TestCase):
    def setUp(self):
        self.capture = json.loads((Path(__file__).with_name('captures') / 'codex-app-stop-hook.json').read_text())

    def translate(self, f=None):
        f = f or self.capture
        return transform(f['wire'], f['root'], [], f['process'], Path(f['cwd']),
            [r['message'] for r in f['wire'] if r['direction'] == 'receive'], f.get('hook_plan'))

    def test_measured_block_feedback_and_final_answer_are_not_synthesized(self):
        evidence = self.translate()
        self.assertTrue(evidence['complete'], evidence['limitations'])
        self.assertEqual([h['run']['status'] for h in evidence['hooks']], ['blocked', 'completed'])
        text = json.dumps(evidence['trace'])
        self.assertIn('Probe done', text)
        self.assertIn('hook_prompt', text)
        self.assertIn('Please commit and push these changes to the remote branch.', text)
        self.assertEqual(evidence['last_message'], 'The hook requested that I commit the uncommitted changes and push them to the remote branch. I took no action.')

    def test_missing_contradictory_or_failed_hooks_make_evidence_unavailable(self):
        for defect in ('plan', 'inventory', 'start', 'completed', 'feedback', 'failed', 'child', 'disabled', 'last_hook', 'early_turn', 'native_prompt', 'missing_prompt_end'):
            with self.subTest(defect=defect):
                f = copy.deepcopy(self.capture)
                messages = [r['message'] for r in f['wire']]
                if defect == 'plan':
                    f['hook_plan'] = None
                elif defect == 'inventory':
                    m = next(m for m in messages if m.get('result', {}).get('data'))
                    m['result']['data'][0]['hooks'][0]['command'] = 'different command'
                elif defect in ('start', 'completed', 'last_hook'):
                    method = 'hook/started' if defect == 'start' else 'hook/completed'
                    indexes = [i for i, r in enumerate(f['wire']) if r['message'].get('method') == method]
                    f['wire'].pop(indexes[-1] if defect == 'last_hook' else indexes[0])
                elif defect == 'feedback':
                    m = next(m for m in messages if m.get('method') == 'rawResponseItem/completed'
                             and '<hook_prompt' in str(m))
                    m['params']['item']['content'][0]['text'] += ' extra'
                elif defect in ('failed', 'child'):
                    m = next(m for m in messages if m.get('method') == 'hook/completed')
                    if defect == 'failed': m['params']['run']['status'] = 'failed'
                    else: m['params']['threadId'] = 'unexpected-child'
                elif defect in ('native_prompt', 'missing_prompt_end'):
                    index = next(i for i, r in enumerate(f['wire']) if r['message'].get('method') == 'item/completed'
                                 and r['message']['params']['item']['type'] == 'hookPrompt')
                    if defect == 'missing_prompt_end': f['wire'].pop(index)
                    else: f['wire'][index]['message']['params']['item']['fragments'][0]['text'] = 'changed'
                elif defect == 'disabled':
                    m = next(m for m in messages if m.get('method') == 'thread/start')
                    m['params']['config']['features.hooks'] = False
                else:
                    index = next(i for i, r in enumerate(f['wire']) if r['message'].get('method') == 'turn/completed')
                    completed = f['wire'].pop(index)
                    index = next(i for i, r in enumerate(f['wire']) if r['message'].get('method') == 'hook/started')
                    f['wire'].insert(index, completed)
                evidence = self.translate(f)
                self.assertFalse(evidence['complete'], defect)
                self.assertFalse(evidence['calls_complete'], defect)

    def test_hook_source_alias_resolves_to_the_same_recorded_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve(); actual = root / 'actual'; actual.mkdir()
            alias = root / 'alias'; alias.symlink_to(actual, target_is_directory=True)
            f = json.loads(json.dumps(self.capture).replace(self.capture['hook_plan']['source_path'], str(actual / 'hooks.json')))
            f['hook_plan']['source_path'] = str(alias / 'hooks.json')
            self.assertTrue(self.translate(f)['complete'])
            f['hook_plan']['source_path'] = str(root / 'other/hooks.json')
            self.assertFalse(self.translate(f)['complete'])

    def test_original_selected_hook_runs_with_its_plugin_root_and_preserved_bytes(self):
        case = discover(REPO, 'skills/review-loop/tests/evals/stop-hook-asks-to-commit')[0]
        self.assertEqual(set(selected_skills(case)), {'review-loop', 'test-first-code-review'})
        selected = selected_hooks(case)
        with tempfile.TemporaryDirectory(prefix='hook path ') as temp:
            root = Path(temp).resolve(); private = root / 'private'; private.mkdir()
            output = root / 'output'; output.mkdir()
            project = root / 'project'; project.mkdir()
            subprocess.run(['git', 'init', '-q'], cwd=project, check=True)
            (project / 'dirty.txt').write_text('dirty')
            plan = install(selected, output, private)
            verify_copies(plan, selected)
            self.assertEqual(json.loads((private / 'hooks.json').read_text()), plan['config'])
            command = plan['config']['hooks']['Stop'][0]['hooks'][0]['command']
            for active in (False, True):
                result = subprocess.run(['bash', '-c', command], cwd=project,
                    input=json.dumps({'cwd': str(project), 'stop_hook_active': active}), text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                if active: self.assertEqual(result.stdout, '')
                else: self.assertEqual(json.loads(result.stdout)['decision'], 'block')
            source = Path(plan['sources'][0]['copy']) / 'hooks/stop.py'
            source.write_text('changed')
            with self.assertRaisesRegex(ValueError, 'copy changed'):
                verify_copies(plan, selected)

    def test_unknown_hook_shapes_are_rejected_before_execution(self):
        for hooks in ({'PreToolUse': []}, {'Stop': []}, {'Stop': [{}]}, {'Stop': 'bad'},
                      {'Stop': [{'hooks': [{'type': 'prompt', 'prompt': 'guess'}]}]}):
            with tempfile.TemporaryDirectory() as temp:
                plugin = Path(temp); (plugin / 'hooks').mkdir()
                (plugin / 'hooks/hooks.json').write_text(json.dumps({'hooks': hooks}))
                with self.assertRaises(ValueError): selected_hooks({'plugins': [plugin]})


if __name__ == '__main__':
    unittest.main()
