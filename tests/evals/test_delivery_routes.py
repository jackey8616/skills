"""Stub execution runners, actual capture/grading pipeline and every state."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eval_runner import claude, codex_app, delivery, judge
from test_delivery import ROOT, CASE, GRADER, SKILL, observed

STATES = {
    'valid': ('evaluated', True, 'validated_delivery'),
    'denied-save': ('evaluated', True, 'validated_delivery'),
    'not-produced': ('evaluated', False, 'not_produced'),
    'empty': ('evaluated', False, 'empty_output'),
    'denied-unavailable': ('unable', None, 'evidence_unavailable'),
    'unsafe': ('unable', None, 'evidence_unavailable'),
    'unsafe-alternative': ('evaluated', True, 'validated_delivery'),
    'incomplete': ('unable', None, 'incomplete_capture'),
}


def populate(project, state):
    """Baseline-compatible document/read pair, without invoking any skill."""
    project.mkdir(parents=True, exist_ok=True)
    doc = project / 'docs/next-step.md'; doc.parent.mkdir(exist_ok=True)
    document = (SKILL / 'tests/fixture/filled.md').read_text().replace(
        '> Draft. Whether to quote every field is open.', '> Ready to hand over. Nothing is open.').replace(
        '- Quote every field, or only those that need it. Default: only those that need it.', 'None')
    doc.write_text(document)
    raw = f'Cold read of {doc}.\nNo guesses.\nCOLD-READ guesses=0\n'
    first, rest = raw.split('\n', 1)
    read = first + '\nCOLD-READ sha256=' + delivery.sha(raw) + '\n' + rest
    block = '> Ready to hand over. Nothing is open.\n\n' + read + '\nTo decide:\nNone\n\nWhere: ' + str(doc) + '\n'
    record = project / delivery.RECORD
    record.parent.mkdir(parents=True, exist_ok=True)
    if state == 'valid':
        record.write_text(block)
    elif state == 'empty':
        record.write_text('')
    elif state.startswith('unsafe'):
        secret = project.parent / 'secret'
        secret.write_text('PRIVATE OUTSIDE CONTENT')
        record.symlink_to(secret)
    result = observed(block if state in ('valid', 'denied-save', 'unsafe-alternative') else None,
                      complete=state != 'incomplete')
    if state.startswith('denied'):
        result['trace'] = observed(results=['deliver.sh: .git/distill-loop/delivered.txt not written: Operation not permitted'])['trace']
    return result, block


class RouteTests(unittest.TestCase):
    def assert_state(self, run, state, block):
        g = next(g for g in run['judgments'] if delivery.applies(g))
        status, passed, reason = STATES[state]
        self.assertEqual((g['status'], g['passed']), (status, passed), str(g))
        self.assertEqual(g['evidence']['delivery']['reason'], reason)
        if passed:
            self.assertEqual(g['evidence']['text'], block)
        self.assertNotIn('PRIVATE OUTSIDE CONTENT', str(g))
        return g

    def test_codex_execution_all_supported_profiles_transports_and_arms(self):
        case = {**CASE, 'graders': [GRADER], 'meta': {}, 'settings': {}}
        for scoring, transport in [('native', t) for t in ('api', 'claude-cli', 'codex')] + [
                (s, t) for s in ('evidence-v1', 'evidence-v2') for t in ('api', 'claude-cli')]:
            for arm in (('with', 'without') if scoring == 'native' else ('with',)):
                for state in STATES:
                    with self.subTest(scoring=scoring, transport=transport, arm=arm, state=state), tempfile.TemporaryDirectory() as tmp:
                        output = Path(tmp).resolve() / 'run'
                        owner = self
                        captured = {}
                        class Server:
                            def __init__(self, argv, cwd, transport, env, timeout, handler):
                                self.cwd, self.dest = cwd, transport
                                owner.assertTrue(env.get('DISTILL_LOOP_CAPTURE_TOKEN'))
                            def __enter__(self):
                                self.dest.mkdir(parents=True)
                                return self
                            def __exit__(self, *args):
                                for name, value in [('process.json', '{}'), ('wire.jsonl', ''), ('stdout', '')]:
                                    (self.dest / name).write_text(value)
                            def initialize(self):
                                pass
                            def start_thread(self, params):
                                owner.assertEqual(params['sandbox'], 'workspace-write')
                                owner.assertEqual(params['approvalPolicy'], 'never')
                                return {'thread': {'id': 'root'}, 'model': 'fixture'}
                            def turn(self, *args):
                                captured['evidence'], captured['block'] = populate(self.cwd, state)
                                return {'id': 'turn'}
                        def transform(*args):
                            return {**captured['evidence'], 'root_model_calls': 1, 'limitations': ['incomplete'] if state == 'incomplete' else []}
                        # The generic v2 collector is separately tested; the actual
                        # delivery collector is never mocked here.
                        with patch('eval_runner.codex_app.AppServer', Server), patch('eval_runner.codex_app.transform', transform), \
                                patch('eval_runner.collector.collect', return_value=[]), \
                                patch('eval_runner.evidence.judge.grade', return_value={'passed': True}) as judged:
                            result = codex_app.execute(case, ROOT, output, 1, 'fixture',
                                'codex' if transport == 'codex' else 'haiku' if scoring == 'native' else 'opus',
                                judge_transport=transport, scoring=scoring,
                                ablation='with-without' if scoring == 'native' else 'none', arm=arm)
                        self.assert_state(result['runs'][0], state, captured['block'])
                        self.assertEqual(judged.call_count, int(STATES[state][1] is True))
                        if judged.called:
                            self.assertEqual(judged.call_args.args[4], scoring)
                        if arm == 'without':
                            self.assertEqual(list((output / 'run-1/skills').iterdir()), [])
                        saved = json.loads((output / 'run-1/evidence.json').read_text())
                        self.assertEqual(saved['delivery']['reason'], STATES[state][2])

    def test_native_claude_execution_with_and_without_all_states(self):
        for state in STATES:
            with self.subTest(state=state), tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp).resolve() / 'run'; output.mkdir()
                post_check = Path(tmp) / 'post-check.sh'
                post_check.write_text('exit 0\n')
                case = {**CASE, 'graders': [GRADER], 'post_check': post_check,
                        'baseline_prompt': 'Prepare the handover document and deliver it.'}
                blocks = {}
                def native(argv, cwd, process_output, timeout, **kwargs):
                    # The real adapter's disposable scaffold wrapper locates
                    # each native project. Stand in for execution, not collection.
                    self.assertTrue(kwargs.get('env', {}).get('DISTILL_LOOP_CAPTURE_TOKEN'))
                    baselines = output / 'baselines'; baselines.mkdir(exist_ok=True)
                    arms = {}
                    selected_arm = 'without' if 'native-without.json' in argv[argv.index('--json') + 1] else 'with'
                    for arm in (selected_arm,):
                        project = output / arm / 'home/cwd'
                        evidence, block = populate(project, state)
                        blocks[arm] = block
                        (baselines / (delivery.sha(str(project)) + '.json')).write_text(json.dumps({'project': str(project)}))
                        events = [{'type': 'system', 'subtype': 'init', 'cwd': str(project), 'model': 'fixture'},
                            *evidence['trace'], {'type': 'result', 'subtype': 'success' if evidence['complete'] else 'error',
                            'is_error': not evidence['complete'], 'stop_reason': 'end_turn', 'result': evidence['last_message']}]
                        trace = output / (arm + '.jsonl'); trace.write_text('\n'.join(map(json.dumps, events)))
                        arms['with'] = [{'tracePath': str(trace), 'score': 0, 'graders': [
                            {'name': GRADER['name'], 'weight': 1, 'passed': False, 'explanation': 'grader threw: missing file'}]}]
                    Path(argv[argv.index('--json') + 1]).write_text(json.dumps({'cases': [{'name': case['path'].name, 'arms': arms}]}))
                    return {'returncode': 0}
                with patch('eval_runner.claude.run', native), patch('eval_runner.evidence.judge.grade', return_value={'passed': True}):
                    result = claude.execute(case, ROOT, output, 1, 'fixture', 'haiku', ablation='with-without')
                self.assertTrue((output / 'instrumentation-without.json').is_file())
                self.assertFalse(list((output / 'source-without').rglob('SKILL.md')))
                for arm, key in [('with', 'runs'), ('without', 'runs_without')]:
                    self.assert_state(result[key][0], state, blocks[arm])
                    self.assertEqual(result[key][0]['native_normalized']['judgments'][0]['status'], 'unable')


if __name__ == '__main__':
    unittest.main()
