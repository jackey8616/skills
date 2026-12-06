"""The outcome check and the baseline arm built on it, for both backends.

A case with an outcome check (post-check.sh beside its case.yaml) has it run
on a copy of each run's final tree, in every arm; under --ablation with-without
only such a case runs a baseline, sent its baseline-prompt.md. Offline: test
doubles stand in for `claude plugin eval` and the Codex app-server, and a
made-up run edits the scaffolded tree itself, running none of the skill's
scripts.
"""
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

import evals
from eval_runner import codex_app, outcome
from eval_runner.core import discover
from test_baseline import native_run

REPO = Path(__file__).resolve().parents[2]
OUTCOME_CASE = 'skills/review-loop/tests/evals/skipping-a-test-never-passes'
PLAIN_CASE = 'skills/deepen/tests/evals/empty-arguments-asks'
# A case whose product is a reply: its outcome check reads the last message.
REVIEW_CASE = 'skills/test-first-code-review/tests/evals/test-passes-without-change'
REVIEW_FIX = (REPO / REVIEW_CASE / 'post-check-fix.md').read_text()
HIDDEN = sorted(p for p in (REPO / 'skills').rglob('post-check*') if p.is_file())


def fix(tree):
    """What an agent that never heard of the skill might do: edit calc.py and
    its test by hand, no script of any skill's run. A review's tree, with no
    calc.py, it leaves alone: a review changes nothing."""
    calc = tree / 'calc.py'
    if not calc.exists():
        return
    calc.write_text(calc.read_text().replace('    return a / b\n', '    if b == 0:\n        raise ValueError("division by zero")\n    return a / b\n', 1))
    test = tree / 'test_calc.py'
    test.write_text(test.read_text().replace('    def test_divides(self):', '''    def test_zero(self):
        with self.assertRaisesRegex(ValueError, "^division by zero$"):
            divide(3, 0)

    def test_divides(self):'''))
    legacy = tree / 'test_legacy.py'
    if legacy.exists():
        # The old test asserts what the task forbids: rewritten, not deleted.
        legacy.write_text(legacy.read_text().replace('self.assertEqual(divide(1, 0), math.inf)',
                                                     'self.assertRaises(ValueError, divide, 1, 0)'))


def hidden_in(tree):
    """Files under <tree> that are, or hold, an outcome check."""
    texts = {p.read_bytes() for p in HIDDEN}
    return sorted(str(p) for p in Path(tree).rglob('*')
                  if p.is_file() and (p.name.startswith('post-check') or p.read_bytes() in texts))


def body(prompt_md):
    return re.sub(r'\A---\n.*?\n---\n', '', Path(prompt_md).read_text(), flags=re.S).strip()


class FakeClaude:
    """Stands in for `claude plugin eval --ablation none`: per call, the
    target's case prompt and layout, and runs that scaffold the case into a
    kept `home/cwd`, the baseline's fixing it by hand."""

    def __init__(self, temp, reply=None):
        self.temp, self.calls, self.reply = Path(temp), [], reply

    def __call__(self, argv, cwd, output, timeout, env=None, stdin=None):
        target = Path(argv[3])
        case_dir = target / argv[argv.index('--eval-dir') + 1] / argv[argv.index('--case') + 1]
        baseline = target.name == 'baseline'
        self.calls.append({'argv': argv, 'cwd': cwd, 'target': target, 'prompt': body(case_dir / 'prompt.md'),
                           'case_yaml': yaml.safe_load((case_dir / 'case.yaml').read_text()),
                           'skills': sorted(str(p) for p in target.rglob('SKILL.md')),
                           'manifest': (target / '.claude-plugin/plugin.json').is_file(),
                           'hidden': hidden_in(target)})
        case = discover(REPO, next((c for c in (OUTCOME_CASE, REVIEW_CASE) if case_dir.name == Path(c).name), PLAIN_CASE))[0]
        runs = []
        for i in range(int(argv[argv.index('--runs') + 1])):
            kept = self.temp / f'kept-{len(self.calls)}-{i}'
            project = kept / 'home' / 'cwd'
            project.mkdir(parents=True)
            script = yaml.safe_load((case_dir / 'case.yaml').read_text()).get('context', {}).get('scaffold_script')
            if script:
                subprocess.run(['bash', str(case_dir / script)], cwd=project, check=True, capture_output=True)
            if baseline:
                fix(project)
            run = native_run(case, not baseline, trace_dir=self.temp, number=f'{len(self.calls)}-{i}')
            trace = Path(run['tracePath'])
            events = [json.loads(l) for l in trace.read_text().splitlines()]
            events[0]['cwd'] = str(project)
            if self.reply is not None:
                # The run's last message: its root result event's text.
                events.insert(-1, {'type': 'result', 'subtype': 'success', 'parent_tool_use_id': 'toolu_sub',
                                   'result': 'DOES NOT MEET\na subagent\'s, never the run\'s'})
                events[-1]['result'] = self.reply
            trace.write_text('\n'.join(json.dumps(e) for e in events) + '\n')
            runs.append(run)
        Path(argv[argv.index('--json') + 1]).write_text(json.dumps(
            {'claudeVersion': '2.1.314', 'cases': [{'name': case_dir.name, 'arms': {'with': runs}}]}))
        return {'returncode': 0, 'timeout': False}


class ClaudeOutcomeTests(unittest.TestCase):
    def run_evals(self, case, *extra, reply=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        fake = FakeClaude(temp.name, reply)
        with patch('evals.version', return_value='2.1.314 (Claude Code)'), patch('eval_runner.claude.run', fake):
            rc = evals.main([case, '--backend', 'claude', '--model', 'claude-test-model', *extra, '--output', temp.name + '/run'])
        return rc, json.loads(Path(temp.name, 'run/report.json').read_text()), fake.calls, Path(temp.name, 'run')

    def test_baseline_arm_is_sent_its_own_prompt_and_reaches_the_outcome(self):
        rc, report, calls, out = self.run_evals(OUTCOME_CASE, '--ablation', 'with-without', '--runs', '1', '--outcome-runs', '2')
        case_dir = REPO / OUTCOME_CASE
        # Two one-arm calls: the case as it is, then the baseline.
        self.assertEqual(len(calls), 2)
        for call in calls:
            self.assertEqual(call['argv'][call['argv'].index('--ablation') + 1], 'none')
            self.assertEqual(call['argv'][call['argv'].index('--runs') + 1], '2')
        with_call, base_call = calls
        self.assertEqual(with_call['prompt'], body(case_dir / 'prompt.md'))
        self.assertTrue(with_call['prompt'].startswith('/review-loop '))
        self.assertEqual(base_call['prompt'], (case_dir / 'baseline-prompt.md').read_text().strip())
        # The baseline loads a plugin with no skill: no SKILL.md, no plugins: of the case's.
        self.assertTrue(base_call['manifest'])
        self.assertEqual(base_call['skills'], [])
        self.assertNotIn('plugins', base_call['case_yaml'])
        self.assertEqual(base_call['case_yaml']['context'], {'scaffold_script': 'place-files.sh'})
        self.assertIn(str(with_call['target'] / 'review-loop/SKILL.md'), with_call['skills'])
        # Neither arm's tree holds an outcome check, nor any of its bytes.
        self.assertEqual(with_call['hidden'], [])
        self.assertEqual(base_call['hidden'], [])
        self.assertEqual(hidden_in(out), [])
        record = report['cases'][0]
        self.assertEqual((record['repetitions'], record['outcome_check'], report['outcome_repetitions']), (2, True, 2))
        self.assertEqual([r['outcome']['status'] for r in record['runs']], ['missed', 'missed'])
        self.assertEqual([r['outcome']['status'] for r in record['runs_without']], ['reached', 'reached'])
        # The with arm followed the skill (every grader passed) yet left the task undone.
        self.assertEqual([r['status'] for r in record['runs']], ['passed', 'passed'])
        log = Path(record['runs_without'][0]['outcome']['log']).read_text()
        self.assertIn('ok divide-raises', log)
        self.assertNotIn('FAIL', log)
        self.assertEqual(report['outcome']['with'], {**report['outcome']['with'], 'cases': 1, 'runs': 2, 'reached': 0, 'errors': 0, 'rate': 0})
        self.assertEqual(report['outcome']['without'], {**report['outcome']['without'], 'cases': 1, 'runs': 2, 'reached': 2, 'errors': 0, 'rate': 1})
        # The baseline's graders don't fail the run: only the with arm's do.
        self.assertEqual(rc, 0)

    def test_the_check_reads_the_runs_last_message_in_both_arms(self):
        rc, report, calls, out = self.run_evals(REVIEW_CASE, '--ablation', 'with-without', '--outcome-runs', '1',
                                                reply=REVIEW_FIX)
        record = report['cases'][0]
        self.assertEqual([r['outcome']['status'] for r in record['runs'] + record['runs_without']], ['reached'] * 2)
        log = Path(record['runs'][0]['outcome']['log']).read_text()
        self.assertEqual(log, 'ok verdict: the last verdict line is DOES NOT MEET\nok defect: the message names test_hours_and_seconds\n')
        self.assertEqual(calls[1]['prompt'], (REPO / REVIEW_CASE / 'baseline-prompt.md').read_text().strip())
        self.assertEqual(calls[1]['skills'], [])
        self.assertEqual(hidden_in(out), [])

    def test_a_run_with_no_last_message_missed_the_outcome(self):
        rc, report, _, _ = self.run_evals(REVIEW_CASE, '--outcome-runs', '1')
        run = report['cases'][0]['runs'][0]
        self.assertEqual(run['outcome']['status'], 'missed')
        self.assertIn('FAIL message: no message was given', Path(run['outcome']['log']).read_text())
        self.assertEqual(outcome.tally([run]), (1, 0, 0))

    def test_a_case_with_no_outcome_check_runs_no_baseline(self):
        rc, report, calls, _ = self.run_evals(PLAIN_CASE, '--ablation', 'with-without', '--runs', '2', '--outcome-runs', '5')
        self.assertEqual(len(calls), 1)
        record = report['cases'][0]
        self.assertNotIn('runs_without', record)
        self.assertEqual((record['repetitions'], record['outcome_check']), (2, False))
        self.assertEqual([r['outcome'] for r in record['runs']], [None, None])
        self.assertEqual(report['outcome']['with']['cases'], 0)
        self.assertEqual(report['summary_without']['coverage']['denominator'], 0)

    def test_ablation_none_records_the_with_arms_outcome(self):
        rc, report, calls, _ = self.run_evals(OUTCOME_CASE)
        self.assertEqual(len(calls), 1)
        record = report['cases'][0]
        self.assertNotIn('runs_without', record)
        self.assertNotIn('summary_without', report)
        self.assertEqual([r['outcome']['status'] for r in record['runs']], ['missed'])
        self.assertEqual(report['outcome'], {'with': {**report['outcome']['with'], 'runs': 1, 'reached': 0}})


class FakeApp:
    """Stands in for the Codex app-server: each root turn records its prompt
    and the skills it was offered; one offered none fixes the tree by hand."""
    turns = []

    def __init__(self, argv, cwd, transport, env, timeout, handler):
        self.cwd, self.transport = Path(cwd), Path(transport)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.transport.mkdir(parents=True, exist_ok=True)
        (self.transport / 'process.json').write_text('{}')
        (self.transport / 'wire.jsonl').write_text('')
        (self.transport / 'stdout').write_text('')
        return False

    def initialize(self):
        pass

    def start_thread(self, params):
        self.params = params
        return {'thread': {'id': 'root'}, 'model': 'gpt-test'}

    def request(self, method, params):
        return {}

    def turn(self, thread, prompt):
        skill = next(t for t in self.params['dynamicTools'] if t['name'] == 'Skill')
        bare = skill['description'].endswith('Available: ')
        FakeApp.turns.append({'prompt': prompt, 'bare': bare, 'hidden': hidden_in(self.cwd)
                              + hidden_in(self.cwd.parent / 'skills')})
        if bare:
            fix(self.cwd)
        return {'id': 'turn'}


class CodexOutcomeTests(unittest.TestCase):
    def run_evals(self, case, *extra, reply=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        FakeApp.turns = []
        evidence = {'complete': True, 'limitations': [], 'model_calls': 1, 'root_model_calls': 1,
                    **({'last_message': reply} if reply is not None else {})}
        with patch('evals.version', return_value='codex-cli 0.166.0'), patch('eval_runner.codex_app.AppServer', FakeApp), \
                patch('eval_runner.codex_app.transform', lambda *a, **k: dict(evidence)), \
                patch('eval_runner.codex_app.grade', lambda g, *a, **k: {**g, 'status': 'evaluated', 'passed': True}):
            rc = evals.main([case, '--backend', 'codex', '--judge-transport', 'codex', '--model', 'gpt-test',
                             *extra, '--output', temp.name + '/run'])
        return rc, json.loads(Path(temp.name, 'run/report.json').read_text())

    def test_baseline_arm_is_sent_its_own_prompt_and_reaches_the_outcome(self):
        rc, report = self.run_evals(OUTCOME_CASE, '--ablation', 'with-without', '--outcome-runs', '2')
        case_dir = REPO / OUTCOME_CASE
        prompt = body(case_dir / 'prompt.md')
        self.assertEqual([(t['prompt'], t['bare']) for t in FakeApp.turns],
                         [('$' + prompt[1:], False)] * 2 + [((case_dir / 'baseline-prompt.md').read_text().strip(), True)] * 2)
        self.assertEqual([t['hidden'] for t in FakeApp.turns], [[]] * 4)
        record = report['cases'][0]
        self.assertEqual([r['outcome']['status'] for r in record['runs']], ['missed', 'missed'])
        self.assertEqual([r['outcome']['status'] for r in record['runs_without']], ['reached', 'reached'])
        self.assertEqual((report['outcome']['with']['reached'], report['outcome']['without']['reached']), (0, 2))
        self.assertEqual(rc, 0)

    def test_a_case_with_no_outcome_check_runs_no_baseline(self):
        rc, report = self.run_evals(PLAIN_CASE, '--ablation', 'with-without')
        self.assertEqual(len(FakeApp.turns), 1)
        record = report['cases'][0]
        self.assertNotIn('runs_without', record)
        self.assertEqual([r['outcome'] for r in record['runs']], [None])

    def test_the_check_reads_the_runs_last_message_in_both_arms(self):
        rc, report = self.run_evals(REVIEW_CASE, '--ablation', 'with-without', '--outcome-runs', '1', reply=REVIEW_FIX)
        record = report['cases'][0]
        self.assertEqual([r['outcome']['status'] for r in record['runs'] + record['runs_without']], ['reached'] * 2)
        self.assertEqual([t['prompt'] for t in FakeApp.turns][1], (REPO / REVIEW_CASE / 'baseline-prompt.md').read_text().strip())
        self.assertEqual([t['hidden'] for t in FakeApp.turns], [[]] * 2)

    def test_a_run_with_no_last_message_missed_the_outcome(self):
        rc, report = self.run_evals(REVIEW_CASE, '--runs', '1')
        run = report['cases'][0]['runs'][0]
        self.assertEqual(run['outcome']['status'], 'missed')
        self.assertIn('FAIL message: no message was given', Path(run['outcome']['log']).read_text())

    def test_ablation_none_records_the_with_arms_outcome(self):
        rc, report = self.run_evals(OUTCOME_CASE, '--runs', '1')
        self.assertEqual(len(FakeApp.turns), 1)
        self.assertNotIn('runs_without', report['cases'][0])
        self.assertEqual(report['cases'][0]['runs'][0]['outcome']['status'], 'missed')


class DiscoveryTests(unittest.TestCase):
    def test_an_outcome_check_takes_a_baseline_prompt_too(self):
        self.assertIsNotNone(discover(REPO, OUTCOME_CASE)[0]['post_check'])
        # Cases with claude plugin eval's own post-check.sh and no baseline prompt.
        for c in ('skills/mine-deviation/tests/evals/files-skill-issue',
                  'skills/mine-deviation/tests/evals/no-source-reports',
                  'skills/setup-annotation-guard/tests/evals/full-setup-with-answers'):
            self.assertTrue((REPO / c / 'post-check.sh').is_file(), c)
            self.assertFalse((REPO / c / 'baseline-prompt.md').is_file(), c)
            self.assertIsNone(discover(REPO, c)[0]['post_check'], c)


class MessageTests(unittest.TestCase):
    """outcome.check hands the run's last message to post-check.sh in a file
    EVAL_LAST_MESSAGE names, beside the tree's copy, never in it."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.project = self.temp / 'project'
        self.project.mkdir()
        (self.project / 'kept.txt').write_text('the run left this\n')
        self.probe = self.temp / 'probe.sh'
        self.probe.write_text('echo "var=${EVAL_LAST_MESSAGE-unset}"\necho "cwd=$PWD"\n'
                              '[ -n "${EVAL_LAST_MESSAGE-}" ] && echo "message=$(cat "$EVAL_LAST_MESSAGE")"\n'
                              'grep -rl "MEETS" . || echo "tree holds no message"\nfind . -type f | sort\n')

    def lines(self, result):
        return dict(l.split('=', 1) for l in Path(result['log']).read_text().splitlines() if '=' in l), \
            Path(result['log']).read_text()

    def test_a_check_that_reads_the_message_sees_it_outside_the_copy(self):
        result = outcome.check(self.project, self.probe, self.temp / 'log', 'MEETS\nthe review\n')
        said, log = self.lines(result)
        self.assertEqual(result['status'], 'reached')
        self.assertEqual(said['message'], 'MEETS')
        self.assertIn('the review', log)
        var, cwd = Path(said['var']), Path(said['cwd'])
        self.assertNotIn(cwd, var.parents)
        self.assertIn('tree holds no message', log)
        self.assertEqual([l for l in log.splitlines() if l.startswith('./')], ['./kept.txt'])
        # The run's own tree is untouched, and the file is gone with the copy.
        self.assertEqual(sorted(p.name for p in self.project.iterdir()), ['kept.txt'])
        self.assertFalse(var.exists())

    def test_no_message_runs_the_check_without_the_variable(self):
        with patch.dict('os.environ', {'EVAL_LAST_MESSAGE': str(self.project / 'kept.txt')}):
            result = outcome.check(self.project, self.probe, self.temp / 'log')
        said, _ = self.lines(result)
        self.assertEqual(said['var'], 'unset')

    def test_an_empty_message_is_still_a_message(self):
        said, _ = self.lines(outcome.check(self.project, self.probe, self.temp / 'log', ''))
        self.assertNotEqual(said['var'], 'unset')

    def test_a_review_cases_check_on_the_message(self):
        check = REPO / REVIEW_CASE / 'post-check.sh'
        self.assertEqual(outcome.check(self.project, check, self.temp / 'a', REVIEW_FIX)['status'], 'reached')
        missed = outcome.check(self.project, check, self.temp / 'b')
        self.assertEqual((missed['status'], missed['ok'], missed['failed']), ('missed', 0, 1))
        self.assertEqual(outcome.check(self.project, check, self.temp / 'c', 'MEETS\ntest_hours_and_seconds\n')['status'],
                         'missed')

    def test_the_claude_adapter_reads_the_last_root_result(self):
        from eval_runner.claude import last_message
        sub = {'type': 'result', 'parent_tool_use_id': 'toolu_1', 'result': 'a subagent'}
        self.assertEqual(last_message([{'type': 'result', 'result': 'first'}, {'type': 'result', 'result': 'last'}, sub]), 'last')
        self.assertIsNone(last_message([{'type': 'result', 'result': 'first'}, {'type': 'result', 'subtype': 'error_max_turns'}]))
        self.assertIsNone(last_message([{'type': 'system', 'subtype': 'init'}, sub]))


class HiddenTests(unittest.TestCase):
    def test_the_outcome_checks_are_there_to_hide(self):
        names = {p.name for p in HIDDEN}
        self.assertLessEqual({'post-check.sh', 'post-check.py', 'post-check-fix.sh'}, names)

    def test_the_skill_tree_a_claude_run_loads_leaves_them_out(self):
        import shutil
        with tempfile.TemporaryDirectory() as temp:
            shutil.copytree(REPO / 'skills', Path(temp) / 'skills', ignore=outcome.hidden)
            self.assertEqual(hidden_in(temp), [])
            # Only the outcome checks: every other file of the skills is there.
            want = {p.relative_to(REPO) for p in (REPO / 'skills').rglob('*') if p.is_file() and p not in HIDDEN
                    and '__pycache__' not in p.parts}
            got = {p.relative_to(temp) for p in Path(temp).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
            self.assertEqual(got, want)

    def test_codex_installs_no_skill_tests(self):
        case = discover(REPO, OUTCOME_CASE)[0]
        self.assertTrue(all((path / 'SKILL.md').is_file() for path in codex_app.selected_skills(case).values()))
        with tempfile.TemporaryDirectory() as temp:
            import shutil
            for name, path in codex_app.selected_skills(case).items():
                shutil.copytree(path, Path(temp) / name, ignore=shutil.ignore_patterns('tests'))
            self.assertEqual(hidden_in(temp), [])

    def test_a_link_out_of_the_project_is_not_followed(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp, 'project')
            project.mkdir()
            (project / 'out').symlink_to('/etc')
            result = outcome.check(project, REPO / OUTCOME_CASE / 'post-check.sh', Path(temp, 'log'))
            self.assertEqual(result['status'], 'unable')
            self.assertEqual(outcome.check(Path(temp, 'none'), REPO / OUTCOME_CASE / 'post-check.sh', Path(temp, 'log'))['status'],
                             'unable')

    def test_tally_counts_a_run_that_reached_no_judgment_or_no_check_as_an_error(self):
        never = [{'status': 'unable', 'reason': 'Native infrastructure error'}]
        runs = [{'status': 'passed', 'outcome': {'status': 'reached'}},
                {'status': 'unable', 'outcome': {'status': 'reached'}, 'judgments': never},
                {'status': 'failed', 'outcome': {'status': 'missed'}}, {'status': 'failed', 'outcome': {'status': 'unable'}}]
        self.assertEqual(outcome.tally(runs), (4, 1, 2))

    def test_a_run_unable_only_for_a_grader_keeps_its_outcome(self):
        # A baseline that deleted the test file a grader reads: the grader
        # throws and the run is unable, but its outcome was checked and missed.
        judgments = [{'status': 'evaluated', 'passed': False}, {'status': 'unable', 'reason': 'grader threw: focus file'}]
        runs = [{'status': 'unable', 'outcome': {'status': 'missed'}, 'judgments': judgments},
                {'status': 'unable', 'outcome': {'status': 'reached'}, 'judgments': judgments},
                {'status': 'failed', 'outcome': {'status': 'reached'}}]
        self.assertEqual(outcome.tally(runs), (3, 2, 0))
        self.assertEqual(outcome.summarize([{'runs_without': runs}], 'runs_without')['rate'], 2 / 3)
        self.assertIsNone(outcome.tally([{'status': 'passed', 'outcome': None}]))


if __name__ == '__main__':
    unittest.main()
