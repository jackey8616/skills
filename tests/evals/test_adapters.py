"""Adapter orchestration tests use explicit test doubles, never claim live scores."""
import json
import copy
import os
import signal
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import evals
from eval_runner import codex, evidence, judge, process
from eval_runner.core import discover, summarize_run

REPO = Path(__file__).resolve().parents[2]


class AdapterTests(unittest.TestCase):
    def test_agent_experiment_records_root_and_child_but_never_a_complete_score(self):
        case = discover(REPO, 'skills/review-loop/tests/evals/empty-arguments-asks')[0]
        original_run = codex.run
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / 'case'
            output.mkdir()
            def process(argv, cwd, output, timeout, env=None, stdin=None):
                if argv[0] == 'bash':
                    return original_run(argv, cwd, output, timeout, env, stdin)
                self.assertIn('features.multi_agent=true', argv)
                home = Path(env['CODEX_HOME']) / 'sessions'
                home.mkdir()
                for name, model, source in [('root', 'root-model', 'exec'), ('child', 'child-model', {'subagent': {'parent_thread_id': 'root'}})]:
                    records = [{'type': 'session_meta', 'payload': {'id': name, 'source': source}},
                               {'type': 'turn_context', 'payload': {'model': model}},
                               {'type': 'token_usage_record'},
                               {'type': 'event_msg', 'payload': {'type': 'task_complete'}}]
                    (home / (name + '.jsonl')).write_text(''.join(json.dumps(e) + '\n' for e in records))
                output.mkdir()
                events = [{'type': 'thread.started', 'thread_id': 'root'},
                          {'type': 'item.completed', 'item': {'type': 'agent_message', 'text': 'done'}},
                          {'type': 'turn.completed'}]
                (output / 'stdout').write_text(''.join(json.dumps(e) + '\n' for e in events))
                return {'stdout': str(output / 'stdout'), 'returncode': 0, 'timeout': False}
            def successful_grades(g, ev, project):
                self.assertFalse(ev['complete'])
                return {**g, 'status': 'evaluated', 'passed': True}
            with patch('eval_runner.codex.run', process), patch('eval_runner.codex.grade', successful_grades):
                result = codex.execute(case, REPO, output, 1, None, 'haiku', agent_experiment=True)
            run = result['runs'][0]
            self.assertEqual(run['status'], 'unable')
            self.assertIsNone(run['score'])
            self.assertEqual(run['execution_model'], 'root-model')
            self.assertTrue(run['agent_experiment'])
            self.assertEqual({s['session_id'] for s in run['sessions']}, {'root', 'child'})
            self.assertEqual({m for s in run['sessions'] for m in s['models']}, {'root-model', 'child-model'})
            self.assertTrue(all(Path(s['path']).is_file() for s in run['sessions']))

    def test_agent_experiment_is_opt_in_and_does_not_enable_hooks(self):
        cases = discover(REPO, 'skills')
        agent_only = [c for c in cases if 'Agent' in c['settings'].get('allowed_tools', []) and all((p / 'SKILL.md').is_file() for p in c['plugins'])]
        self.assertEqual(len(agent_only), 26)
        self.assertTrue(all(codex.limitations(c) for c in agent_only))
        self.assertTrue(all(not codex.limitations(c, agent_experiment=True) for c in agent_only))
        hooks = [c for c in cases if any(not (p / 'SKILL.md').is_file() for p in c['plugins'])]
        self.assertTrue(all(any('hook' in r for r in codex.limitations(c, agent_experiment=True)) for c in hooks))

    def test_cli_profile_matches_measured_settings_and_discloses_extra_context(self):
        fixture = json.loads(Path(__file__).with_name('cli-judge-settings.json').read_text())
        transport = judge.CLIJudge(Path('/unused-offline-output'))
        self.assertEqual(transport.argv, fixture['argv'])
        self.assertEqual(transport.overrides, fixture['environment_overrides'])
        native = judge.request_body('fixed protocol evidence')
        request = copy.deepcopy(fixture['request'])
        additional = request.pop('messages')
        original = native.pop('messages')
        self.assertEqual(request, native)
        self.assertEqual(additional[0], original[0])
        self.assertEqual(len(additional), 2)
        self.assertEqual(additional[1]['role'], 'system')
        self.assertIn('# Environment', additional[1]['content'])
        self.assertIn('not byte-identical', transport.profile['additional_context'])

    def test_cli_judge_keeps_original_prompt_and_three_independent_votes(self):
        calls = []
        with tempfile.TemporaryDirectory() as temp:
            transport = judge.CLIJudge(Path(temp) / 'judge')
            def process(argv, cwd, output, timeout, env=None, stdin=None):
                calls.append((argv, cwd, stdin))
                self.assertEqual(env['CLAUDE_CODE_DISABLE_THINKING'], '1')
                self.assertEqual(argv[argv.index('--model') + 1], judge.PROFILE['model'])
                self.assertEqual(argv[argv.index('--system-prompt') + 1], judge.SYSTEM[-1])
                self.assertEqual(argv[argv.index('--effort') + 1], 'medium')
                self.assertEqual(argv[argv.index('--tools') + 1], '')
                self.assertNotIn('--bare', argv)
                output.mkdir(parents=True)
                result = self.cli_result('PASS' if len(calls) != 2 else 'FAIL')
                (output / 'stdout').write_text(json.dumps(result))
                return {'stdout': str(output / 'stdout'), 'returncode': 0, 'timeout': False}
            with patch('eval_runner.judge.version', return_value='2.1.314 (Claude Code)'), patch('eval_runner.judge.run', process):
                result = judge.grade('original criterion', 'last_message', 'observed answer', transport)
            self.assertEqual(result['votes'], [True, False, True])
            self.assertTrue(result['passed'])
            self.assertEqual(len({str(c[1]) for c in calls}), 3)
            self.assertEqual({c[2] for c in calls}, {judge.prompt('original criterion', 'last_message', 'observed answer')})
            self.assertEqual(result['request']['kind'], 'claude-cli')
            self.assertIn('additional_context', result['judge'])
            self.assertTrue(all('cli_result' in r for r in result['responses']))
            self.assertTrue((Path(temp) / 'judge/vote-3/request.json').is_file())

    @staticmethod
    def cli_result(text='PASS'):
        return {'is_error': False, 'subtype': 'success', 'stop_reason': 'end_turn',
                'num_turns': 1, 'permission_denials': [], 'result': text,
                'modelUsage': {judge.PROFILE['model']: {
                    'canonicalModel': judge.PROFILE['model'], 'provider': 'firstParty',
                    'maxOutputTokens': 128000, 'thinkingTokens': 0}}}

    def test_cli_judge_rejects_incomplete_wrong_model_and_failed_process(self):
        invalid = [[], {}, self.cli_result() | {'is_error': True},
                   self.cli_result() | {'stop_reason': 'max_tokens'},
                   self.cli_result() | {'num_turns': 2},
                   self.cli_result() | {'modelUsage': {'wrong-model': {}}}]
        thinking = copy.deepcopy(self.cli_result())
        thinking['modelUsage'][judge.PROFILE['model']]['thinkingTokens'] = -1
        invalid.append(thinking)
        for body in invalid + ['process-failure']:
            with self.subTest(body=body), tempfile.TemporaryDirectory() as temp:
                def process(argv, cwd, output, timeout, env=None, stdin=None):
                    output.mkdir(parents=True)
                    (output / 'stdout').write_text(json.dumps(body))
                    return {'stdout': str(output / 'stdout'), 'returncode': 1 if body == 'process-failure' else 0, 'timeout': False}
                with patch('eval_runner.judge.version', return_value='2.1.314 (Claude Code)'), patch('eval_runner.judge.run', process):
                    result = judge.grade('criterion', 'last_message', 'answer', judge.CLIJudge(Path(temp)))
                self.assertIsNone(result['passed'])
                self.assertIn('unavailable', result)
        with tempfile.TemporaryDirectory() as temp, patch('eval_runner.judge.version', return_value='unknown'), patch('eval_runner.judge.run') as process:
            result = judge.grade('criterion', 'last_message', 'answer', judge.CLIJudge(Path(temp)))
            self.assertIsNone(result['passed'])
            process.assert_not_called()

    def test_cli_judge_preserves_nonzero_usage_without_changing_request_settings(self):
        body = json.loads((Path(__file__).with_name('captures') / 'claude-judge-nonzero-usage.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            def process(argv, cwd, output, timeout, env=None, stdin=None):
                self.assertEqual(argv[argv.index('--thinking') + 1], 'disabled')
                self.assertEqual(env['CLAUDE_CODE_DISABLE_THINKING'], '1')
                output.mkdir(parents=True)
                (output / 'stdout').write_text(json.dumps(body))
                return {'stdout': str(output / 'stdout'), 'returncode': 0, 'timeout': False}
            with patch('eval_runner.judge.version', return_value='2.1.314 (Claude Code)'), patch('eval_runner.judge.run', process):
                result = judge.grade('criterion', 'last_message', 'answer', judge.CLIJudge(Path(temp)))
            self.assertTrue(result['passed'])
            self.assertEqual(result['votes'], [True, True, True])
            self.assertEqual(result['responses'][0]['cli_result']['modelUsage'][judge.PROFILE['model']]['thinkingTokens'], 552)

    def test_codex_orchestration_isolated_skills_and_recorded_model(self):
        case = discover(REPO, 'skills/deepen/tests/evals/empty-arguments-asks')[0]
        private_paths = []
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / 'case'
            output.mkdir()
            def process(argv, cwd, output, timeout, env=None, stdin=None):
                self.assertEqual(stdin, '$deepen')
                self.assertIn('--ignore-user-config', argv)
                self.assertIn('--ignore-rules', argv)
                self.assertNotIn('expected_outcome', stdin)
                private = Path(env['CODEX_HOME'])
                self.assertFalse((cwd / '.agents').exists())
                self.assertTrue((private / 'skills/deepen/SKILL.md').is_file())
                self.assertFalse((private / 'skills/deepen/tests').exists())
                self.assertEqual((private / 'skills/deepen').resolve(), (cwd.parent / 'skills/deepen').resolve())
                private_paths.append(private)
                session = private / 'sessions/x.jsonl'
                session.parent.mkdir()
                session.write_text(json.dumps({'type': 'turn_context', 'payload': {'model': 'test-double'}}) + '\n' + json.dumps({'type': 'token_usage_record'}) + '\n' + json.dumps({'type': 'event_msg', 'payload': {'type': 'task_complete'}}) + '\n')
                (cwd / 'agent-created.txt').write_text('observed artifact')
                output.mkdir()
                raw = Path(__file__).with_name('captures') / 'codex-empty-arguments.jsonl'
                (output / 'stdout').write_bytes(raw.read_bytes())
                (output / 'stderr').write_text('')
                return {'stdout': str(output / 'stdout'), 'stderr': str(output / 'stderr'), 'returncode': 0, 'timeout': False}
            def grade(g, ev, project):
                return evidence.grade(g, ev, project, lambda text: {'text': 'PASS', 'model': judge.PROFILE['model']})
            with patch.dict(os.environ, {'CODEX_HOME': str(Path(temp) / 'empty-auth')}), patch('eval_runner.codex.run', process), patch('eval_runner.codex.grade', grade):
                result = codex.execute(case, REPO, output, 1, None, 'haiku')
            # exec JSONL observes shell commands only: the case's judgments on
            # Read, Write, Edit, NotebookEdit, Glob and Grep calls stay unable,
            # so the run is partial, never a full pass.
            judgments = {j['name']: j for j in result['runs'][0]['judgments']}
            self.assertEqual(result['runs'][0]['status'], 'unable')
            self.assertIsNone(result['runs'][0]['score'])
            for name, j in judgments.items():
                if j['config']['type'] == 'tool_used' and j['config']['tool'] != 'Bash':
                    self.assertEqual((j['status'], j['passed']), ('unable', None), name)
                    self.assertEqual(j['reason'], 'Complete equivalent tool-call evidence is unavailable')
                else:
                    self.assertEqual((j['status'], j['passed']), ('evaluated', True), name)
            self.assertEqual(result['runs'][0]['execution_model'], 'test-double')
            self.assertEqual(result['runs'][0]['model_turns'], 1)
            self.assertTrue(all(not p.exists() for p in private_paths))
            self.assertTrue((output / 'run-1/skills/deepen/SKILL.md').is_file())
            self.assertTrue((output / 'run-1/evidence.json').is_file())
            saved = json.loads((output / 'run-1/evidence.json').read_text())
            self.assertEqual(saved['created_files'], 'agent-created.txt')
            self.assertTrue((output / 'run-1/files-before.json').is_file())
            self.assertTrue((output / 'run-1/files-after.json').is_file())
            self.assertEqual([g['text'] for g in result['runs'][0]['judgments']], [g['text'] for g in case['graders']])

    def test_interruption_retains_all_selected_cases(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch('evals.version', return_value='codex-cli 0.166.0'), patch('eval_runner.codex.execute', side_effect=KeyboardInterrupt):
                rc = evals.main(['skills/deepen', '--backend', 'codex', '--model', 'requested-execution-model', '--judge-model', 'claude-haiku-5-5', '--output', temp + '/run'])
            report = json.loads(Path(temp, 'run/report.json').read_text())
            selected = len(discover(REPO, 'skills/deepen'))
            self.assertGreater(selected, 1)
            self.assertEqual(rc, 2)
            self.assertEqual(len(report['cases']), selected)
            self.assertEqual(report['summary']['coverage']['denominator'], selected)
            self.assertEqual(report['summary']['unable'], selected)
            self.assertTrue(report['sources_unchanged'])
            for case in report['cases']:
                self.assertEqual(case['requested_execution_model'], 'requested-execution-model')
                self.assertEqual(case['execution_model'], [None])
                self.assertEqual(case['judge']['requested_model'], 'claude-haiku-5-5')
                self.assertEqual(case['judge']['system'], judge.SYSTEM)
                self.assertIsNone(case['runs'][0]['execution_model'])
                self.assertEqual(case['runs'][0]['requested_execution_model'], 'requested-execution-model')
                self.assertEqual(case['runs'][0]['judge'], case['judge'])

    def test_concurrency_runs_cases_at_once_and_keeps_selection_order(self):
        selected = [c['id'] for c in discover(REPO, 'skills/distill-loop')]
        self.assertGreater(len(selected), 3)
        barrier = threading.Barrier(3, timeout=20)
        lock = threading.Lock()
        live, most = [0], [0]

        def execute(case, repo, dest, runs, *args, **kwargs):
            with lock:
                live[0] += 1
                most[0] = max(most[0], live[0])
            if selected.index(case['id']) < 3:
                barrier.wait()  # breaks, failing the test, unless three cases run at once
            time.sleep(0.05)
            with lock:
                live[0] -= 1
            return {'runs': [summarize_run([{**g, 'status': 'evaluated', 'passed': True} for g in case['graders']])
                             for _ in range(runs)]}

        with tempfile.TemporaryDirectory() as temp:
            with patch('evals.version', return_value='codex-cli 0.166.0'), patch('eval_runner.codex.execute', side_effect=execute):
                rc = evals.main(['skills/distill-loop', '--backend', 'codex', '--judge-model', 'claude-haiku-5-5',
                                 '--concurrency', '3', '--output', temp + '/run'])
            report = json.loads(Path(temp, 'run/report.json').read_text())
            self.assertEqual(rc, 0)
            self.assertEqual(most[0], 3)
            self.assertEqual([c['id'] for c in report['cases']], selected)
            self.assertEqual(report['summary']['coverage']['numerator'], len(selected))
            self.assertEqual(report['summary']['passed'], len(selected))
            self.assertTrue(report['sources_unchanged'])
            self.assertEqual(sorted(p.name for p in Path(temp, 'run').glob('case-*')),
                             [f'case-{n:03d}' for n in range(len(selected))])
            for case in report['cases']:
                self.assertEqual(case['runs'][0]['judge'], case['judge'])

    def test_concurrency_bounds_and_regrade_refusal(self):
        for value in ('0', '9'):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as temp, self.assertRaises(SystemExit):
                evals.main(['skills/deepen', '--backend', 'codex', '--concurrency', value, '--output', temp + '/run'])
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(SystemExit):
            evals.main(['--backend', 'codex', '--regrade-agent-trace', temp + '/report.json',
                        '--concurrency', '2', '--output', temp + '/run'])

    def test_concurrent_interruption_stops_running_children_and_keeps_every_case(self):
        selected = [c['id'] for c in discover(REPO, 'skills/distill-loop')]
        self.assertGreater(len(selected), 3)
        sleeping = threading.Event()
        children = []

        def execute(case, repo, dest, runs, *args, **kwargs):
            if case['id'] == selected[1]:
                sleeping.set()
                result = process.run(['sleep', '60'], dest, dest / 'child', 120)
                children.append(result)
            else:
                self.assertTrue(sleeping.wait(20))
                time.sleep(0.2)
                raise KeyboardInterrupt
            return {'runs': [summarize_run([{**g, 'status': 'evaluated', 'passed': True} for g in case['graders']])
                             for _ in range(runs)]}

        with tempfile.TemporaryDirectory() as temp:
            started = time.monotonic()
            with patch('evals.version', return_value='codex-cli 0.166.0'), patch('eval_runner.codex.execute', side_effect=execute):
                rc = evals.main(['skills/distill-loop', '--backend', 'codex', '--judge-model', 'claude-haiku-5-5',
                                 '--concurrency', '2', '--output', temp + '/run'])
            self.assertLess(time.monotonic() - started, 30)
            report = json.loads(Path(temp, 'run/report.json').read_text())
            self.assertEqual(rc, 2)
            self.assertEqual([c['id'] for c in report['cases']], selected)
            reasons = [{j['reason'] for j in c['runs'][0]['judgments']} for c in report['cases']]
            self.assertEqual(reasons[:2], [{'Interrupted by operator'}] * 2)
            self.assertEqual(reasons[2:], [{'Execution pending'}] * (len(selected) - 2))
            self.assertEqual(report['summary']['unable'], len(selected))
            self.assertTrue(report['sources_unchanged'])
            self.assertEqual(len(children), 1)
            self.assertNotEqual(children[0]['returncode'], 0)
            # A later run may start children again.
            self.assertEqual(process.run(['true'], temp, Path(temp, 'after'), 10)['returncode'], 0)

    def test_ctrl_c_during_concurrent_cases_stops_every_child(self):
        selected = [c['id'] for c in discover(REPO, 'skills/distill-loop')]
        both = threading.Barrier(3, timeout=20)
        children = []

        def execute(case, repo, dest, runs, *args, **kwargs):
            both.wait()
            children.append(process.run(['sleep', '60'], dest, dest / 'child', 120))
            return {'runs': [summarize_run([{**g, 'status': 'evaluated', 'passed': True} for g in case['graders']])
                             for _ in range(runs)]}

        def operator():
            both.wait()
            time.sleep(0.5)
            os.kill(os.getpid(), signal.SIGINT)

        with tempfile.TemporaryDirectory() as temp:
            started = time.monotonic()
            threading.Thread(target=operator, daemon=True).start()
            with patch('evals.version', return_value='codex-cli 0.166.0'), patch('eval_runner.codex.execute', side_effect=execute):
                rc = evals.main(['skills/distill-loop', '--backend', 'codex', '--judge-model', 'claude-haiku-5-5',
                                 '--concurrency', '2', '--output', temp + '/run'])
            self.assertLess(time.monotonic() - started, 30)
            report = json.loads(Path(temp, 'run/report.json').read_text())
            self.assertEqual(rc, 2)
            reasons = [{j['reason'] for j in c['runs'][0]['judgments']} for c in report['cases']]
            self.assertEqual(reasons[:2], [{'Interrupted by operator'}] * 2)
            self.assertEqual(reasons[2:], [{'Execution pending'}] * (len(selected) - 2))
            self.assertEqual(len(children), 2)
            self.assertTrue(all(c['returncode'] != 0 for c in children))

    def test_adapter_error_and_unsupported_version_keep_configuration(self):
        for backend, backend_version, error in (
            ('codex', 'codex-cli 0.166.0', OSError('could not start adapter')),
            ('claude', '2.1.314 (Claude Code)', OSError('could not start adapter')),
            ('codex', 'codex-cli unknown', None),
        ):
            with self.subTest(backend=backend, version=backend_version), tempfile.TemporaryDirectory() as temp:
                with patch('evals.version', return_value=backend_version), patch(f'eval_runner.{backend}.execute', side_effect=error) as execute:
                    rc = evals.main(['skills/deepen/tests/evals/empty-arguments-asks', '--backend', backend,
                                     '--model', 'requested-model', '--runs', '2', '--output', temp + '/run'])
                report = json.loads(Path(temp, 'run/report.json').read_text())
                case = report['cases'][0]
                self.assertEqual(rc, 2)
                self.assertEqual(case['requested_execution_model'], 'requested-model')
                self.assertEqual(case['execution_model'], [None, None])
                self.assertEqual(case['judge']['requested_model'], 'haiku')
                self.assertEqual(case['judge']['model'], judge.PROFILE['model'])
                for result in case['runs']:
                    self.assertIsNone(result['execution_model'])
                    self.assertEqual(result['requested_execution_model'], 'requested-model')
                    self.assertEqual(result['judge']['system'], judge.SYSTEM)
                if error is None:
                    execute.assert_not_called()

    def test_judge_failure_keeps_partial_responses_and_evidence(self):
        calls = []
        def transport(text):
            calls.append(text)
            if len(calls) == 2:
                raise ValueError('judge unavailable')
            return {'text': 'PASS', 'model': judge.PROFILE['model']}
        result = judge.grade('original criterion', 'last_message', 'observed answer', transport)
        self.assertIsNone(result['passed'])
        self.assertEqual(result['unavailable'], 'judge unavailable')
        self.assertEqual(len(result['responses']), 1)
        self.assertIn('observed answer', result['request']['messages'][0]['content'][0]['text'])
