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
HIDDEN = sorted(p for p in (REPO / 'skills').rglob('post-check*') if p.is_file())


def fix(tree):
    """What an agent that never heard of the skill might do: edit calc.py and
    its test by hand, no script of any skill's run."""
    calc = tree / 'calc.py'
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

    def __init__(self, temp):
        self.temp, self.calls = Path(temp), []

    def __call__(self, argv, cwd, output, timeout, env=None, stdin=None):
        target = Path(argv[3])
        case_dir = target / argv[argv.index('--eval-dir') + 1] / argv[argv.index('--case') + 1]
        baseline = target.name == 'baseline'
        self.calls.append({'argv': argv, 'cwd': cwd, 'target': target, 'prompt': body(case_dir / 'prompt.md'),
                           'case_yaml': yaml.safe_load((case_dir / 'case.yaml').read_text()),
                           'skills': sorted(str(p) for p in target.rglob('SKILL.md')),
                           'manifest': (target / '.claude-plugin/plugin.json').is_file(),
                           'hidden': hidden_in(target)})
        case = discover(REPO, OUTCOME_CASE if case_dir.name == Path(OUTCOME_CASE).name else PLAIN_CASE)[0]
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
            trace.write_text('\n'.join(json.dumps(e) for e in events) + '\n')
            runs.append(run)
        Path(argv[argv.index('--json') + 1]).write_text(json.dumps(
            {'claudeVersion': '2.1.314', 'cases': [{'name': case_dir.name, 'arms': {'with': runs}}]}))
        return {'returncode': 0, 'timeout': False}


class ClaudeOutcomeTests(unittest.TestCase):
    def run_evals(self, case, *extra):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        fake = FakeClaude(temp.name)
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
    def run_evals(self, case, *extra):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        FakeApp.turns = []
        evidence = {'complete': True, 'limitations': [], 'model_calls': 1, 'root_model_calls': 1}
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
