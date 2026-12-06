"""The baseline arm of --ablation with-without, for both backends, and each
run's token counts and duration. Offline: test doubles stand in for every CLI.
test_outcome.py has the cases with an outcome check, the only ones that run a
baseline."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import evals
from eval_runner import claude, codex_app
from eval_runner.app_server import ProtocolError
from eval_runner.core import discover, summarize_run
from eval_runner.usage import claude_usage, codex_usage

REPO = Path(__file__).resolve().parents[2]
CAPTURES = Path(__file__).with_name('captures')
CASE = 'skills/deepen/tests/evals/empty-arguments-asks'


def native_run(case, passed, model='claude-test-model', trace_dir=None, number=0, arm='with'):
    """One run of `claude plugin eval --json`, every grader judged, and its trace."""
    trace = None
    if trace_dir is not None:
        trace = trace_dir / f'{arm}-{number}.jsonl'
        trace.write_text('\n'.join(json.dumps(e) for e in (
            {'type': 'system', 'subtype': 'init', 'model': model},
            {'type': 'result', 'subtype': 'success', 'usage': {'input_tokens': 1, 'output_tokens': 1},
             'modelUsage': {model: {'inputTokens': 100, 'cacheReadInputTokens': 40, 'cacheCreationInputTokens': 10,
                                    'outputTokens': 7}}})) + '\n')
    graders = [{'name': g['name'], 'passed': passed, 'weight': 1, 'withOnly': False, 'scored': True,
                'explanation': 'judge votes', 'judgeVotes': [passed] * 3, 'evidence': 'observed'}
               for g in case['graders']]
    return {'score': 1 if passed else 0, 'passed': passed, 'error': None, 'durationSeconds': 12,
            'tracePath': str(trace) if trace else None, 'graders': graders}


class ClaudeBaselineTests(unittest.TestCase):
    def test_with_without_runs_a_case_with_no_outcome_check_with_the_skill_only(self):
        case = discover(REPO, CASE)[0]
        calls = []
        with tempfile.TemporaryDirectory() as temp:
            traces = Path(temp, 'traces')
            traces.mkdir()

            def fake_run(argv, cwd, output, timeout, env=None, stdin=None):
                calls.append(argv)
                result = Path(argv[argv.index('--json') + 1])
                runs = int(argv[argv.index('--runs') + 1])
                arms = {'with': [native_run(case, True, trace_dir=traces, number=i) for i in range(runs)]}
                if argv[argv.index('--ablation') + 1] == 'with-without':
                    arms['without'] = [native_run(case, False, trace_dir=traces, number=i, arm='without') for i in range(runs)]
                result.write_text(json.dumps({'claudeVersion': '2.1.314', 'cases': [{'name': case['path'].name, 'arms': arms}]}))
                return {'returncode': 0, 'timeout': False}

            with patch('evals.version', return_value='2.1.314 (Claude Code)'), patch('eval_runner.claude.run', fake_run):
                rc = evals.main([CASE, '--backend', 'claude', '--ablation', 'with-without', '--runs', '2',
                                 '--model', 'claude-test-model', '--output', temp + '/run'])
            report = json.loads(Path(temp, 'run/report.json').read_text())
        # One one-arm call: the case has no outcome check, so no baseline.
        self.assertEqual(len(calls), 1)
        argv = calls[0]
        self.assertEqual(argv[argv.index('--ablation') + 1], 'none')
        self.assertEqual(rc, 0)
        self.assertEqual(report['ablation'], 'with-without')
        self.assertEqual(report['model'], 'claude-test-model')
        self.assertEqual(report['judge'], {'profile': 'native', 'transport': 'claude plugin eval',
                                           'model': 'claude-haiku-5-5'})
        record = report['cases'][0]
        self.assertEqual([r['status'] for r in record['runs']], ['passed', 'passed'])
        self.assertNotIn('runs_without', record)
        self.assertEqual(report['summary']['passed'], 1)
        self.assertEqual(report['summary_without']['coverage']['denominator'], 0)
        for result in record['runs']:
            self.assertEqual(result['usage'], {'input_tokens': 150, 'cached_input_tokens': 40, 'output_tokens': 7})
            self.assertEqual(result['duration_seconds'], 12)
            self.assertEqual(result['execution_model'], 'claude-test-model')
        self.assertIsInstance(report['duration_seconds'], float)

    def test_ablation_none_passes_none_and_records_no_baseline(self):
        case = discover(REPO, CASE)[0]
        with tempfile.TemporaryDirectory() as temp:
            traces = Path(temp, 'traces')
            traces.mkdir()

            def fake_run(argv, cwd, output, timeout, env=None, stdin=None):
                self.assertEqual(argv[argv.index('--ablation') + 1], 'none')
                Path(argv[argv.index('--json') + 1]).write_text(json.dumps({'cases': [
                    {'name': case['path'].name, 'arms': {'with': [native_run(case, True, trace_dir=traces)]}}]}))
                return {'returncode': 0, 'timeout': False}

            with patch('evals.version', return_value='2.1.314 (Claude Code)'), patch('eval_runner.claude.run', fake_run):
                rc = evals.main([CASE, '--backend', 'claude', '--output', temp + '/run'])
            report = json.loads(Path(temp, 'run/report.json').read_text())
        self.assertEqual(rc, 0)
        self.assertEqual(report['ablation'], 'none')
        self.assertNotIn('runs_without', report['cases'][0])
        self.assertNotIn('summary_without', report)
        # bench/testdata/report-claude.json, which bench.test.sh ingests, has the shape evals.py writes.
        sample = json.loads((REPO / 'bench/testdata/report-claude.json').read_text())
        self.assertEqual(set(report), set(sample))
        self.assertEqual(set(report['cases'][0]), set(sample['cases'][0]))
        self.assertEqual(set(report['cases'][0]['runs'][0]), set(sample['cases'][0]['runs'][0]))
        self.assertEqual((sample['backend'], sample['mode'], sample['schema_version']), ('claude', 'run', report['schema_version']))

    def test_with_only_grader_is_an_indicator_outside_the_score(self):
        case = discover(REPO, CASE)[0]
        skill = {'name': '09-skill-fired', 'path': 'x', 'sha256': 'x', 'text': '',
                 'config': {'type': 'tool_used', 'tool': 'Skill', 'min': 1}}
        case = {**case, 'graders': case['graders'] + [skill]}
        source = native_run(case, True)
        source['graders'][-1].update(withOnly=True)
        result = claude.normalize(case, {'arms': {'with': [source]}}, 1, 'with', True)[0]
        self.assertEqual(result['status'], 'passed')
        self.assertEqual(result['score'], 1)
        self.assertEqual([j['name'] for j in result['indicators']], ['09-skill-fired'])
        # The without arm may not list it at all: still an indicator, never missing evidence.
        without = native_run(case, False)
        without['graders'].pop()
        result = claude.normalize(case, {'arms': {'without': [without]}}, 1, 'without', True)[0]
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['indicators'][0]['passed'], None)
        # Under --ablation none a with-only judgment stays outside every arm, as before.
        self.assertEqual(claude.normalize(case, {'arms': {'with': [source]}}, 1)[0]['status'], 'unable')
        # An arm run as its own --ablation none call, where the native
        # evaluator scored the with-only grader, in a with-without report: still
        # an indicator, and the native score, over every grader, still checked.
        scored = native_run(case, True)
        scored['graders'][0].update(passed=False)
        scored['score'] = (len(case['graders']) - 1) / len(case['graders'])
        result = claude.normalize(case, {'arms': {'with': [scored]}}, 1, 'with', True)[0]
        self.assertEqual((result['status'], [j['name'] for j in result['indicators']]), ('failed', ['09-skill-fired']))
        self.assertEqual(result['indicators'][0]['passed'], True)
        scored['score'] = 0.5
        self.assertEqual(claude.normalize(case, {'arms': {'with': [scored]}}, 1, 'with', True)[0]['status'], 'unable')

    def test_ablation_refusals(self):
        for extra in (['--judge-profile', 'evidence-v2'], ['--regrade-agent-trace', 'report.json']):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as temp, self.assertRaises(SystemExit):
                evals.main(['--backend', 'codex', '--ablation', 'with-without', *extra, '--output', temp + '/run'])


class FakeServer:
    """Stands in for the app-server: records the thread it is asked to start, then fails."""
    started = []

    def __init__(self, argv, cwd, transport, env, timeout, handler):
        self.transport = Path(transport)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def initialize(self):
        pass

    def start_thread(self, params):
        FakeServer.started.append(params)
        raise ProtocolError('fake app-server: no model here')


class CodexBaselineTests(unittest.TestCase):
    def run_arm(self, case_path, arm, temp):
        case = discover(REPO, case_path)[0]
        FakeServer.started = []
        output = Path(temp) / arm
        with patch('eval_runner.codex_app.AppServer', FakeServer):
            result = codex_app.execute(case, REPO, output, 1, None, 'haiku', ablation='with-without', arm=arm)
        return result, output / 'run-1', FakeServer.started[0]

    def test_without_arm_installs_no_skill_and_no_hook(self):
        case_path = 'skills/review-loop/tests/evals/stop-hook-asks-to-commit'
        with tempfile.TemporaryDirectory() as temp:
            with_result, with_root, with_params = self.run_arm(case_path, 'with', temp)
            without_result, without_root, without_params = self.run_arm(case_path, 'without', temp)
            self.assertIn('review-loop', [p.name for p in (with_root / 'skills').iterdir()])
            self.assertTrue((with_root / 'hook-plugins').is_dir())
            self.assertEqual(list((without_root / 'skills').iterdir()), [])
            self.assertFalse((without_root / 'hook-plugins').exists())
        skill_tool = lambda params: next(t for t in params['dynamicTools'] if t['name'] == 'Skill')
        self.assertIn('review-loop', skill_tool(with_params)['description'])
        self.assertTrue(skill_tool(without_params)['description'].endswith('Available: '))
        self.assertTrue(with_params['config']['features.hooks'])
        self.assertFalse(without_params['config']['features.hooks'])
        for result in (with_result, without_result):
            self.assertEqual(result['runs'][0]['status'], 'unable')
            self.assertIsNone(result['runs'][0]['usage'])
            self.assertIsInstance(result['runs'][0]['duration_seconds'], float)

    def test_without_arm_only_under_with_without(self):
        case = discover(REPO, CASE)[0]
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(ValueError):
            codex_app.execute(case, REPO, Path(temp), 1, None, 'haiku', arm='without')

    def test_with_without_runs_a_case_with_no_outcome_check_in_the_with_arm_only(self):
        arms = []

        def execute(case, repo, dest, runs, *args, arm='with', **kwargs):
            arms.append((case['id'], arm, kwargs.get('ablation'), dest.name))
            passed = arm == 'with'
            return {'runs': [summarize_run([{**g, 'status': 'evaluated', 'passed': passed} for g in case['graders']])
                             | {'usage': {'input_tokens': 5, 'cached_input_tokens': 0, 'output_tokens': 1},
                                'duration_seconds': 3.0} for _ in range(runs)],
                    'execution_model': ['gpt-test'] * runs}

        with tempfile.TemporaryDirectory() as temp:
            with patch('evals.version', return_value='codex-cli 0.166.0'), patch('eval_runner.codex_app.execute', side_effect=execute):
                rc = evals.main(['skills/deepen', '--backend', 'codex', '--ablation', 'with-without',
                                 '--judge-transport', 'codex', '--model', 'gpt-test', '--output', temp + '/run'])
            report = json.loads(Path(temp, 'run/report.json').read_text())
        selected = [c['id'] for c in discover(REPO, 'skills/deepen')]
        self.assertEqual(rc, 0)
        self.assertEqual(arms, [(c, 'with', 'with-without', f'case-{selected.index(c):03d}') for c in selected])
        self.assertEqual(report['judge'], {'profile': 'native', 'transport': 'codex', 'model': 'gpt-6.2-sol'})
        self.assertEqual(report['summary']['passed'], len(selected))
        self.assertEqual(report['summary_without']['coverage']['denominator'], 0)
        for case in report['cases']:
            self.assertNotIn('runs_without', case)
            self.assertEqual(case['runs'][0]['usage']['input_tokens'], 5)
        # bench/testdata/report-codex.json, which bench.test.sh ingests, has the shape evals.py writes.
        sample = json.loads((REPO / 'bench/testdata/report-codex.json').read_text())
        self.assertEqual(set(report), set(sample))
        self.assertLessEqual(set(report['cases'][0]), set(sample['cases'][0]))
        self.assertEqual((sample['backend'], sample['ablation'], sample['mode']), ('codex', 'with-without', 'run'))


class UsageTests(unittest.TestCase):
    def test_codex_usage_sums_every_model_response(self):
        wire = json.loads((CAPTURES / 'codex-app-stop-hook.json').read_text())['wire']
        usages = [r['message']['params']['usage'] for r in wire
                  if r.get('direction') == 'receive' and (r.get('message') or {}).get('method') == 'rawResponse/completed']
        self.assertGreater(len(usages), 1)
        self.assertEqual(codex_usage(wire), {'input_tokens': sum(u['inputTokens'] for u in usages),
                                             'cached_input_tokens': sum(u['cachedInputTokens'] for u in usages),
                                             'output_tokens': sum(u['outputTokens'] for u in usages)})
        self.assertIsNone(codex_usage([]))

    def test_claude_usage_reads_the_result_event(self):
        body = json.loads((CAPTURES / 'claude-judge-nonzero-usage.json').read_text())
        self.assertEqual(claude_usage([{'type': 'system'}, {**body, 'type': 'result'}]),
                         {'input_tokens': 12377, 'cached_input_tokens': 0, 'output_tokens': 557})
        without_model_usage = {k: v for k, v in body.items() if k != 'modelUsage'}
        self.assertEqual(claude_usage([{**without_model_usage, 'type': 'result'}]),
                         {'input_tokens': 12377, 'cached_input_tokens': 0, 'output_tokens': 557})
        self.assertIsNone(claude_usage([{'type': 'system'}]))


if __name__ == '__main__':
    unittest.main()
