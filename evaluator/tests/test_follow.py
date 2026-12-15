"""follow_rate_evaluator.py, for both vendors: each case with its skill loaded,
graded by its graders, no outcome check run and none in its report; each
run's token counts and duration; and a report bench.py reads. Offline: test
doubles stand in for every CLI."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eval_runner import claude, codex_app, runner
from eval_runner.app_server import ProtocolError
from eval_runner.core import discover, summarize_run
from eval_runner.follow import FollowRate
from eval_runner.usage import claude_usage, codex_usage

REPO = Path(__file__).resolve().parents[2]
CAPTURES = Path(__file__).with_name('captures')
CASE = 'skills/deepen/tests/evals/empty-arguments-asks'
# A case with an outcome check: the follow rate runs it, and never its check.
OUTCOME_CASE = 'skills/review-loop/tests/evals/skipping-a-test-never-passes'
# An active complete-rate case whose hidden reference solution other cases'
# fixtures carry as their starting code, but for a blank line.
SHARED_CASE = 'skills/review-loop/tests/evals/json-patch-regression-contract'
# A case whose place-files.sh sources its skill's shared tests/fixture/.
FIXTURE_CASE = 'skills/distill-loop/tests/evals/destination-without-the-word'
sys.path.insert(0, str(REPO / 'bench'))
import bench  # noqa: E402


def follow(argv):
    return runner.main(FollowRate(), argv)


def native_run(case, passed, model='claude-test-model', trace_dir=None, number=0):
    """One run of `claude plugin eval --json`, every grader judged, and its trace."""
    trace = None
    if trace_dir is not None:
        trace = trace_dir / f'with-{number}.jsonl'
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


def keys(value):
    """Every key in a JSON value, at any depth."""
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys(v)}
    if isinstance(value, list):
        return {k for v in value for k in keys(v)}
    return set()


def no_check(*args, **kwargs):
    raise AssertionError('the follow rate ran an outcome check')


class ClaudeFollowTests(unittest.TestCase):
    def run_follow(self, case_path, runs='2'):
        case = discover(REPO, case_path)[0]
        calls = []
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        traces = Path(temp.name, 'traces')
        traces.mkdir()

        def scaffold(script):
            if not script.exists():
                return None
            return subprocess.run(['bash', str(script)], cwd=tempfile.mkdtemp(dir=temp.name),
                                  capture_output=True, stdin=subprocess.DEVNULL).returncode

        def fake_run(argv, cwd, output, timeout, env=None, stdin=None):
            target = Path(argv[3])
            skills = target if target.name == 'skills' else target.parent
            calls.append({'argv': argv, 'hidden': sorted(str(p) for p in target.rglob('post-check*')),
                          # Every case and file in the copy of skills/ the run loads.
                          'cases': sorted(str(p.parent.relative_to(skills)) for p in skills.rglob('case.yaml')),
                          'texts': {str(p): p.read_bytes() for p in skills.rglob('*') if p.is_file()},
                          # The exit status of the case's own scaffold, run from the copy;
                          # None for a case with none.
                          'scaffold': scaffold(skills / case['path'].relative_to(REPO / 'skills') / 'place-files.sh')})
            n = int(argv[argv.index('--runs') + 1])
            Path(argv[argv.index('--json') + 1]).write_text(json.dumps({'claudeVersion': '2.1.314', 'cases': [
                {'name': case['path'].name, 'arms': {'with': [native_run(case, True, trace_dir=traces, number=i)
                                                              for i in range(n)]}}]}))
            return {'returncode': 0, 'timeout': False}

        with patch.dict(os.environ, {'TMPDIR': temp.name}), patch('eval_runner.runner.version', return_value='2.1.314 (Claude Code)'), \
                patch('eval_runner.claude.run', fake_run), patch('eval_runner.outcome.check', no_check):
            rc = follow([case_path, '--runs', runs, '--model', 'claude-test-model', '--output', 'run'])
        return rc, json.loads(Path(temp.name, 'run/report.json').read_text()), calls, Path(temp.name, 'run/report.json')

    def test_one_native_call_graded_by_its_graders(self):
        rc, report, calls, _ = self.run_follow(CASE)
        self.assertEqual(len(calls), 1)
        argv = calls[0]['argv']
        self.assertEqual(argv[1:3], ['plugin', 'eval'])
        self.assertEqual(argv[argv.index('--runs') + 1], '2')
        self.assertEqual(rc, 0)
        self.assertEqual((report['evaluator'], report['vendor'], report['runs_per_case']), ('follow-rate', 'claude', 2))
        self.assertEqual(report['model'], 'claude-test-model')
        self.assertEqual(report['judge'], {'transport': 'claude plugin eval', 'model': 'claude-haiku-5-5'})
        record = report['cases'][0]
        self.assertEqual([r['status'] for r in record['runs']], ['passed', 'passed'])
        self.assertEqual(report['summary']['passed'], 1)
        for result in record['runs']:
            self.assertEqual(result['usage'], {'input_tokens': 150, 'cached_input_tokens': 40, 'output_tokens': 7})
            self.assertEqual(result['duration_seconds'], 12)
            self.assertEqual(result['execution_model'], 'claude-test-model')
        self.assertIsInstance(report['duration_seconds'], float)

    def test_a_case_with_an_outcome_check_runs_no_post_check_and_reports_no_outcome(self):
        rc, report, calls, _ = self.run_follow(OUTCOME_CASE, '1')
        self.assertTrue((REPO / OUTCOME_CASE / 'post-check.sh').is_file())
        # The skills claude plugin eval loads hold no outcome check: it can't run one.
        self.assertEqual(calls[0]['hidden'], [])
        self.assertEqual(rc, 0)
        self.assertFalse({k for k in keys(report) if 'outcome' in k or 'baseline' in k or 'without' in k})

    def test_no_other_case_is_within_reach(self):
        # Another case's fixture can hold this case's answer: no other case is
        # in the skills a run loads, and so no copy of its reference, even one
        # that differs from it only in blank lines.
        for selection in (CASE, OUTCOME_CASE, FIXTURE_CASE, SHARED_CASE):
            with self.subTest(case=selection):
                rc, _, calls, _ = self.run_follow(selection, '1')
                self.assertEqual(rc, 0)
                own = Path(selection).relative_to('skills')
                self.assertEqual(calls[0]['cases'], [str(own)])
                # Its scaffold still builds from the copy, a shared fixture
                # included, and no per-case test script is in it.
                self.assertIn(calls[0]['scaffold'], (0, None) if selection == CASE else (0,))
                self.assertEqual([p for p in calls[0]['texts'] if p.endswith('.test.sh')], [])
        def plain(text):
            return b''.join(text.split())
        reference = plain((REPO / SHARED_CASE / 'post-check-reference.py').read_bytes())
        # In the repository, other cases do carry it.
        self.assertTrue([p for p in (REPO / 'skills').rglob('jsonpatch.py') if plain(p.read_bytes()) == reference])
        self.assertEqual([path for path, text in calls[0]['texts'].items() if plain(text) == reference], [])

    def test_its_report_is_one_bench_py_reads(self):
        _, report, _, path = self.run_follow(CASE)
        rows, meta = bench.read_report(path, 'follow-rate')
        self.assertEqual([r[:6] for r in rows], [('deepen', 'empty-arguments-asks', 2, 2, 0, 1.0)])
        self.assertEqual((meta['vendor'], meta['model'], meta['runs_per_case'], meta['judge']),
                         ('claude', 'claude-test-model', 2, ('claude plugin eval', 'claude-haiku-5-5')))
        self.assertEqual(meta['tokens'], {'input_tokens': 300, 'cached_input_tokens': 80, 'output_tokens': 14})
        self.assertEqual(len(meta['graders']), len(report['cases'][0]['runs'][0]['judgments']))
        with self.assertRaises(ValueError):
            bench.read_report(path, 'complete-rate')

    def test_a_with_only_judgment_is_unable_never_scored(self):
        case = discover(REPO, CASE)[0]
        source = native_run(case, True)
        source['graders'][-1].update(withOnly=True)
        self.assertEqual(claude.normalize(case, {'arms': {'with': [source]}}, 1)[0]['status'], 'unable')
        scored = native_run(case, True)
        scored['score'] = 0.5
        self.assertEqual(claude.normalize(case, {'arms': {'with': [scored]}}, 1)[0]['status'], 'unable')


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


class CodexFollowTests(unittest.TestCase):
    def test_the_skill_and_its_hooks_are_installed(self):
        case = discover(REPO, 'skills/review-loop/tests/evals/stop-hook-asks-to-commit')[0]
        FakeServer.started = []
        with tempfile.TemporaryDirectory() as temp, patch('eval_runner.codex_app.AppServer', FakeServer):
            result = codex_app.execute(case, REPO, Path(temp), 1, None)
            root = Path(temp) / 'run-1'
            self.assertIn('review-loop', [p.name for p in (root / 'skills').iterdir()])
            self.assertTrue((root / 'hook-plugins').is_dir())
        params = FakeServer.started[0]
        skill_tool = next(t for t in params['dynamicTools'] if t['name'] == 'Skill')
        self.assertIn('review-loop', skill_tool['description'])
        self.assertTrue(params['config']['features.hooks'])
        run = result['runs'][0]
        self.assertEqual(run['status'], 'unable')
        self.assertIsNone(run['usage'])
        self.assertNotIn('outcome', run)
        self.assertIsInstance(run['duration_seconds'], float)
        self.assertEqual(result['judge']['transport'], 'codex')

    def test_a_report_with_no_outcome_and_codex_its_judge(self):
        def execute(case, repo, dest, runs, model, **kwargs):
            self.assertEqual(kwargs, {})
            return {'runs': [summarize_run([{**g, 'status': 'evaluated', 'passed': True} for g in case['graders']])
                             | {'usage': {'input_tokens': 5, 'cached_input_tokens': 0, 'output_tokens': 1},
                                'duration_seconds': 3.0} for _ in range(runs)],
                    'execution_model': ['gpt-test'] * runs}

        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {'TMPDIR': temp}), patch('eval_runner.runner.version', return_value='codex-cli 0.177.1'), \
                    patch('eval_runner.codex_app.execute', side_effect=execute):
                rc = follow(['skills/deepen', '--vendor', 'codex', '--model', 'gpt-test', '--output', 'run'])
            report = json.loads(Path(temp, 'run/report.json').read_text())
            rows, meta = bench.read_report(Path(temp, 'run/report.json'), 'follow-rate')
        selected = [c['id'] for c in discover(REPO, 'skills/deepen')]
        self.assertEqual(rc, 0)
        self.assertEqual(report['judge'], {'transport': 'codex', 'model': 'gpt-6.2-sol'})
        self.assertEqual(report['summary']['passed'], len(selected))
        self.assertFalse({k for k in keys(report) if 'outcome' in k})
        self.assertEqual(len(rows), len(selected))
        self.assertEqual((meta['vendor'], meta['judge']), ('codex', ('codex', 'gpt-6.2-sol')))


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
