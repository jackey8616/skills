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

from eval_runner import judge, process, runner
from eval_runner.follow import FollowRate
from eval_runner.complete import CompleteRate
from eval_runner.core import discover, summarize_run

REPO = Path(__file__).resolve().parents[2]


def follow(argv):
    """follow_rate_evaluator.py's main."""
    return runner.main(FollowRate(), argv)


class AdapterTests(unittest.TestCase):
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

    def test_interruption_retains_all_selected_cases(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {'TMPDIR': temp}), patch('eval_runner.runner.version', return_value='codex-cli 0.177.1'), patch('eval_runner.codex_app.execute', side_effect=KeyboardInterrupt):
                rc = follow(['skills/deepen', '--vendor', 'codex', '--model', 'requested-execution-model', '--output', 'run'])
            report = json.loads(Path(temp, 'run/report.json').read_text())
            selected = len(discover(REPO, 'skills/deepen'))
            self.assertGreater(selected, 1)
            self.assertEqual(rc, runner.INTERRUPTED)
            self.assertTrue(report['interrupted'])
            self.assertEqual(len(report['cases']), selected)
            self.assertEqual(report['summary']['coverage']['denominator'], selected)
            self.assertEqual(report['summary']['unable'], selected)
            self.assertTrue(report['sources_unchanged'])
            self.assertEqual(report['model'], 'requested-execution-model')
            self.assertEqual(report['judge'], {'transport': 'codex', 'model': judge.CODEX_PROFILE['model']})
            for case in report['cases']:
                self.assertEqual(case['model'], 'requested-execution-model')
                self.assertIsNone(case['runs'][0].get('execution_model'))
            self.assertEqual({j['reason'] for j in report['cases'][0]['runs'][0]['judgments']}, {'Interrupted by operator'})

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
            with patch.dict(os.environ, {'TMPDIR': temp}), patch('eval_runner.runner.version', return_value='codex-cli 0.177.1'), patch('eval_runner.codex_app.execute', side_effect=execute):
                rc = follow(['skills/distill-loop', '--vendor', 'codex',
                                 '--concurrency', '3', '--output', 'run'])
            report = json.loads(Path(temp, 'run/report.json').read_text())
            self.assertEqual(rc, 0)
            self.assertEqual(most[0], 3)
            self.assertEqual([c['id'] for c in report['cases']], selected)
            self.assertEqual(report['summary']['coverage']['numerator'], len(selected))
            self.assertEqual(report['summary']['passed'], len(selected))
            self.assertTrue(report['sources_unchanged'])
            self.assertEqual(sorted(p.name for p in Path(temp, 'run').glob('case-*')),
                             [f'case-{n:03d}' for n in range(len(selected))])
            self.assertFalse(report['interrupted'])

    def test_concurrency_and_runs_bounds(self):
        for rate in (FollowRate(), CompleteRate()):
            for flag, value in (('--concurrency', '0'), ('--concurrency', '9'), ('--runs', '0'), ('--runs', '51')):
                with self.subTest(rate=rate.name, flag=flag, value=value), tempfile.TemporaryDirectory() as temp, \
                        patch.dict(os.environ, {'TMPDIR': temp}), self.assertRaises(SystemExit):
                    runner.main(rate, ['skills', '--vendor', 'codex', flag, value, '--output', 'run'])
                self.assertFalse(Path(temp, 'run').exists())

    def test_removed_flags_are_refused(self):
        for rate in (FollowRate(), CompleteRate()):
            for flags in (['--backend', 'codex'], ['--ablation', 'with-without'], ['--regrade-agent-trace', 'r.json'],
                          ['--regrade-delivery', 'r.json'], ['--judge-profile', 'native'], ['--judge-transport', 'codex'],
                          ['--judge-model', 'haiku'], ['--outcome-runs', '3']):
                with self.subTest(rate=rate.name, flags=flags), tempfile.TemporaryDirectory() as temp, \
                        patch.dict(os.environ, {'TMPDIR': temp}), self.assertRaises(SystemExit):
                    runner.main(rate, ['skills/deepen', *flags, '--output', 'run'])

    def test_only_the_follow_rate_mentions_a_judge_in_its_help(self):
        import contextlib
        import io
        for rate, judged in ((FollowRate(), True), (CompleteRate(), False)):
            out = io.StringIO()
            with self.subTest(rate=rate.name), contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
                runner.main(rate, ['--help'])
            self.assertEqual('judge' in out.getvalue(), judged, out.getvalue())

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
            with patch.dict(os.environ, {'TMPDIR': temp}), patch('eval_runner.runner.version', return_value='codex-cli 0.177.1'), patch('eval_runner.codex_app.execute', side_effect=execute):
                rc = follow(['skills/distill-loop', '--vendor', 'codex',
                                 '--concurrency', '2', '--output', 'run'])
            self.assertLess(time.monotonic() - started, 30)
            report = json.loads(Path(temp, 'run/report.json').read_text())
            self.assertEqual(rc, runner.INTERRUPTED)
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

    def test_case_finished_while_an_interruption_is_recorded_keeps_its_result(self):
        # Case 0 is interrupted; case 1 finishes while the main thread is still
        # writing case 0's record, so as_completed never yields it. Its result
        # is the one it finished with, never Execution pending.
        selected = [c['id'] for c in discover(REPO, 'skills/distill-loop')]
        started = threading.Event()
        interrupted = threading.Event()
        finished = threading.Event()

        def execute(case, repo, dest, runs, *args, **kwargs):
            if case['id'] == selected[0]:
                self.assertTrue(started.wait(20))
                interrupted.set()
                raise KeyboardInterrupt
            started.set()
            self.assertTrue(interrupted.wait(20))
            time.sleep(0.1)
            finished.set()
            return {'runs': [summarize_run([{**g, 'status': 'evaluated', 'passed': True} for g in case['graders']])
                             for _ in range(runs)]}

        from eval_runner.core import aggregate as real_aggregate

        def aggregate(cases):
            if interrupted.is_set():
                finished.wait(20)
            return real_aggregate(cases)

        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {'TMPDIR': temp}), patch('eval_runner.runner.version', return_value='codex-cli 0.177.1'), patch('eval_runner.codex_app.execute', side_effect=execute), \
                    patch('eval_runner.follow.aggregate', side_effect=aggregate):
                rc = follow(['skills/distill-loop', '--vendor', 'codex',
                                 '--concurrency', '2', '--output', 'run'])
            report = json.loads(Path(temp, 'run/report.json').read_text())
            self.assertEqual(rc, runner.INTERRUPTED)
            self.assertEqual([c['id'] for c in report['cases']], selected)
            self.assertEqual({j['reason'] for j in report['cases'][0]['runs'][0]['judgments']}, {'Interrupted by operator'})
            self.assertEqual(report['cases'][1]['runs'][0]['status'], 'passed')
            reasons = [{j['reason'] for j in c['runs'][0]['judgments']} for c in report['cases'][2:]]
            self.assertEqual(reasons, [{'Execution pending'}] * (len(selected) - 2))

    def test_ctrl_c_while_a_finished_case_is_recorded_keeps_its_result(self):
        # Ctrl-C reaches the main thread while it stores a case that finished:
        # the case keeps its result, the run still writes its whole report,
        # and the cases not started stay pending, in either path.
        selected = [c['id'] for c in discover(REPO, 'skills/distill-loop')]

        class Run(dict):
            raised = False

            def setdefault(self, *args):
                if not Run.raised:
                    Run.raised = True
                    raise KeyboardInterrupt
                return super().setdefault(*args)

        started_cases = set()
        started_lock = threading.Lock()

        def execute(case, repo, dest, runs, *args, **kwargs):
            with started_lock:
                started_cases.add(case['id'])
            if case['id'] != selected[0]:
                time.sleep(0.5)
            return {'runs': [Run(summarize_run([{**g, 'status': 'evaluated', 'passed': True} for g in case['graders']]))
                             for _ in range(runs)]}

        for concurrency in ('1', '2'):
            Run.raised = False
            started_cases.clear()
            with self.subTest(concurrency=concurrency), tempfile.TemporaryDirectory() as temp:
                with patch.dict(os.environ, {'TMPDIR': temp}), patch('eval_runner.runner.version', return_value='codex-cli 0.177.1'), patch('eval_runner.codex_app.execute', side_effect=execute):
                    rc = follow(['skills/distill-loop', '--vendor', 'codex',
                                     '--concurrency', concurrency, '--output', 'run'])
                report = json.loads(Path(temp, 'run/report.json').read_text())
                self.assertEqual(rc, runner.INTERRUPTED)
                self.assertTrue(report['interrupted'])
                self.assertTrue(report['sources_unchanged'])
                self.assertEqual(report['cases'][0]['runs'][0]['status'], 'passed')
                # A worker may finish case 0 and start another queued case
                # before the main thread stores that finished result. The
                # contract concerns cases actually not started, not fixed
                # positions after the initial concurrency window.
                for later in report['cases'][1:]:
                    result = later['runs'][0]
                    if later['id'] not in started_cases:
                        self.assertEqual({j['reason'] for j in result['judgments']}, {'Execution pending'})
                    elif result['status'] != 'passed':
                        self.assertEqual({j['reason'] for j in result['judgments']}, {'Interrupted by operator'})
                    else:
                        self.assertTrue(all(j['passed'] for j in result['judgments']))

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
            with patch.dict(os.environ, {'TMPDIR': temp}), patch('eval_runner.runner.version', return_value='codex-cli 0.177.1'), patch('eval_runner.codex_app.execute', side_effect=execute):
                rc = follow(['skills/distill-loop', '--vendor', 'codex',
                                 '--concurrency', '2', '--output', 'run'])
            self.assertLess(time.monotonic() - started, 30)
            report = json.loads(Path(temp, 'run/report.json').read_text())
            self.assertEqual(rc, runner.INTERRUPTED)
            reasons = [{j['reason'] for j in c['runs'][0]['judgments']} for c in report['cases']]
            self.assertEqual(reasons[:2], [{'Interrupted by operator'}] * 2)
            self.assertEqual(reasons[2:], [{'Execution pending'}] * (len(selected) - 2))
            self.assertEqual(len(children), 2)
            self.assertTrue(all(c['returncode'] != 0 for c in children))

    def test_adapter_error_and_unsupported_version_keep_configuration(self):
        for backend, backend_version, error in (
            ('codex', 'codex-cli 0.177.1', OSError('could not start adapter')),
            ('claude', '2.1.314 (Claude Code)', OSError('could not start adapter')),
            ('codex', 'codex-cli unknown', None),
            ('codex', 'codex-cli 0.166.0', None),
        ):
            with self.subTest(backend=backend, version=backend_version), tempfile.TemporaryDirectory() as temp:
                with patch.dict(os.environ, {'TMPDIR': temp}), patch('eval_runner.runner.version', return_value=backend_version), patch({'codex': 'eval_runner.codex_app.execute', 'claude': 'eval_runner.claude.execute'}[backend], side_effect=error) as execute:
                    rc = follow(['skills/deepen/tests/evals/empty-arguments-asks', '--vendor', backend,
                                     '--model', 'requested-model', '--runs', '2', '--output', 'run'])
                report = json.loads(Path(temp, 'run/report.json').read_text())
                case = report['cases'][0]
                self.assertEqual(rc, 2)
                self.assertEqual((report['model'], case['model']), ('requested-model', 'requested-model'))
                self.assertEqual(report['judge']['model'], judge.PROFILE['model'] if backend == 'claude' else judge.CODEX_PROFILE['model'])
                self.assertEqual(len(case['runs']), 2)
                for result in case['runs']:
                    self.assertIsNone(result['execution_model'])
                    self.assertEqual(result['status'], 'unable')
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
