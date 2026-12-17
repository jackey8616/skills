"""calibrate.py: a batch named before it runs, whether the cases are still
the batch's, and a complete rate report judged against it. Offline: the
reports are made up, in report.json's shape; no run, no model."""
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import calibrate
from eval_runner import outcome
from eval_runner.complete import CompleteRate
from eval_runner.core import discover

REPO = Path(__file__).resolve().parents[2]


def made_run(status):
    return {'status': status, 'outcome': {'status': status}, 'usage': None, 'duration_seconds': 1.0}


def side(reached, missed=0, errored=0):
    return {'runs': [made_run('reached')] * reached + [made_run('missed')] * missed + [made_run('unable')] * errored}


def batch_of(repo, **kw):
    args = Namespace(selection='skills', model='gpt-test', vendor='codex', runs=10, at_most=6)
    for k, v in kw.items():
        setattr(args, k, v)
    return calibrate.designate(repo, args)


class Copy:
    """review-loop and test-first-code-review, copied to a repo of their own."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        for skill in ('review-loop', 'test-first-code-review'):
            shutil.copytree(REPO / 'skills' / skill, self.repo / 'skills' / skill, symlinks=True,
                            ignore=shutil.ignore_patterns('__pycache__'))
        return self.repo

    def __exit__(self, *exc):
        self.tmp.cleanup()


def quiet(f, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = f(*args)
    return rc, out.getvalue()


class DesignateTests(unittest.TestCase):
    def test_a_batch_names_each_case_the_complete_rate_runs_with_its_content(self):
        batch = batch_of(REPO)
        chosen = CompleteRate().select(discover(REPO, 'skills'))
        self.assertEqual(sorted(batch['cases']), sorted(c['id'] for c in chosen))
        for c in chosen:
            self.assertEqual(batch['cases'][c['id']], {'identity': c['identity'], 'skills': c['skills']})
        # Retired cases are not in it; each skill keeps cases in it.
        self.assertNotIn('review-loop/red-check-gets-fixed', batch['cases'])
        self.assertNotIn('test-first-code-review/minutes-fix-meets', batch['cases'])
        for skill in ('review-loop', 'test-first-code-review'):
            self.assertTrue(any(k.startswith(skill + '/') for k in batch['cases']))
            self.assertIn('post-check.py', batch['shared'][f'skills/{skill}/tests/evals'])
        self.assertEqual((batch['vendor'], batch['vendor_version'], batch['model']), ('codex', 'codex-cli 0.177.1', 'gpt-test'))
        self.assertEqual((batch['runs_per_side'], batch['without_reached_at_most']), (10, 6))
        self.assertEqual(len(batch['identity']), 64)

    def test_the_cli_prints_it_and_refuses_a_bar_above_the_runs(self):
        rc, out = quiet(calibrate.main, ['designate', '--model', 'gpt-test'])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)['kind'], calibrate.KIND)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            calibrate.main(['designate', '--model', 'm', '--runs', '5', '--at-most', '6'])


class StatusTests(unittest.TestCase):
    def test_unchanged_then_each_change_named(self):
        with Copy() as repo, tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'batch.json'
            path.write_text(json.dumps(batch_of(repo)))
            rc, out = quiet(calibrate.status, repo, path)
            self.assertEqual(rc, 0)
            self.assertTrue(out.startswith('unchanged: batch '))
            evals = repo / 'skills/test-first-code-review/tests/evals'
            p = evals / 'test-asserts-nothing/baseline-prompt.md'
            p.write_text(p.read_text().replace('regression test', 'test'))
            (evals / 'post-check.py').write_text((evals / 'post-check.py').read_text() + '\n')
            rc, out = quiet(calibrate.status, repo, path)
            self.assertEqual(rc, 2)
            self.assertEqual(out.splitlines(), [
                "test-first-code-review/test-asserts-nothing: its content is not the batch's",
                "skills/test-first-code-review/tests/evals/post-check.py: not the batch's"])

    def test_bytecode_from_running_the_scripts_or_tests_changes_nothing(self):
        with Copy() as repo, tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'batch.json'
            path.write_text(json.dumps(batch_of(repo)))
            subprocess.run([sys.executable, '-c', 'import review_loop'], cwd=repo / 'skills/review-loop/scripts', check=True)
            self.assertTrue(list((repo / 'skills/review-loop/scripts/__pycache__').glob('review_loop.*.pyc')))
            for d in ('skills/test-first-code-review/tests/evals/test-asserts-nothing/files/base/__pycache__',
                      'skills/review-loop/tests/evals/__pycache__'):
                (repo / d).mkdir(parents=True)
                (repo / d / 'x.cpython-313.pyc').write_bytes(b'\0')
            rc, out = quiet(calibrate.status, repo, path)
            self.assertEqual((rc, out.split(',')[0]), (0, f'unchanged: batch {json.loads(path.read_text())["identity"][:12]}'))
            # A file that isn't bytecode is a change, wherever it is.
            (repo / 'skills/review-loop/scripts/__pycache__.py').write_text('x = 1\n')
            rc, out = quiet(calibrate.status, repo, path)
            self.assertEqual(rc, 2)

    def test_a_skill_changed_names_its_cases(self):
        with Copy() as repo, tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'batch.json'
            path.write_text(json.dumps(batch_of(repo)))
            skill = repo / 'skills/review-loop/SKILL.md'
            skill.write_text(skill.read_text() + '\n')
            rc, out = quiet(calibrate.status, repo, path)
            self.assertEqual(rc, 2)
            # Every case loads review-loop: the two review-loop cases.
            self.assertEqual(sorted(out.splitlines()), [
                "review-loop/divide-callers-each-tested: its skills are not the batch's",
                "review-loop/divide-places-each-tested: its skills are not the batch's"])


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.batch = batch_of(REPO)
        self.batch['designated_at'] = '2026-12-16T00:00:00.000000Z'
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.path = self.dir / 'batch.json'
        self.path.write_text(json.dumps(self.batch))
        sources = {e: {**files, 'some-case/case.yaml': {'sha256': 'x', 'mode': 420, 'link': None}}
                   for e, files in self.batch['shared'].items()}
        self.sources = sources

    def report(self, sides=None, **kw):
        """A report of the batch: each case 3 of 10 reached without and 9 of
        10 with, unless sides says otherwise; kw replaces its fields."""
        sides = sides or {}
        cases = [{'id': k, 'identity': v['identity'], 'skills': v['skills'],
                  'without': sides.get(k, (side(3, 7), side(9, 1)))[0],
                  'with': sides.get(k, (side(3, 7), side(9, 1)))[1]} for k, v in self.batch['cases'].items()]
        report = {'evaluator': 'complete-rate', 'mode': 'run', 'vendor': 'codex', 'vendor_version': 'codex-cli 0.177.1',
                  'model': 'gpt-test', 'runs_per_case': 10, 'interrupted': False, 'sources_unchanged': True,
                  'started_at': '2026-12-16T01:00:00.000000Z', 'revision': 'abc', 'cases': cases}
        report['summary'] = CompleteRate().summarize(cases)
        report['gap'] = CompleteRate().compare(cases)
        report.update(kw)
        out = self.dir / 'run'
        out.mkdir(exist_ok=True)
        (out / 'report.json').write_text(json.dumps(report))
        for name in ('source-before.json', 'source-after.json'):
            (out / name).write_text(json.dumps(self.sources))
        return out

    def check(self, out):
        return quiet(calibrate.check, self.path, out)

    def test_every_case_at_or_under_the_bar_meets_it(self):
        first = sorted(self.batch['cases'])[0]
        rc, out = self.check(self.report({first: (side(6, 4), side(2, 8))}))
        self.assertEqual(rc, 0, out)
        self.assertIn(f'| {first} | 6 / 10 (60%) | 0 | 2 / 10 (20%) | 0 | -40 pp | met |', out)
        self.assertIn('| 3 / 10 (30%) | 0 | 9 / 10 (90%) | 0 | +60 pp | met |', out)
        self.assertIn(f'{len(self.batch["cases"])} of {len(self.batch["cases"])} cases met the bar.', out)
        n = len(self.batch['cases'])
        self.assertIn(f'Over every case: without the skill {3 * (n - 1) + 6} / {10 * n} reached, 0 errored; '
                      f'with the skill {9 * (n - 1) + 2} / {10 * n} reached, 0 errored; gap ', out)

    def test_seven_reached_without_is_not_met(self):
        first = sorted(self.batch['cases'])[0]
        rc, out = self.check(self.report({first: (side(7, 3), side(10))}))
        self.assertEqual(rc, 1)
        self.assertIn(f'| {first} | 7 / 10 (70%) | 0 | 10 / 10 (100%) | 0 | +30 pp | not met |', out)

    def test_an_errored_run_on_either_side_is_neither_dropped_nor_a_miss(self):
        first = sorted(self.batch['cases'])[0]
        rc, out = self.check(self.report({first: (side(2, 7, 1), side(10))}))
        self.assertEqual(rc, 1)
        self.assertIn(f'| {first} | 2 / 9 (22%) | 1 | 10 / 10 (100%) | 0 | +78 pp | not shown: 1 errored without the skill |', out)
        # An error with the skill is no successful calibration either, however
        # few the runs without it reached.
        rc, out = self.check(self.report({first: (side(2, 8), side(4, 0, 6))}))
        self.assertEqual(rc, 1)
        self.assertIn(f'| {first} | 2 / 10 (20%) | 0 | 4 / 4 (100%) | 6 | +80 pp | not shown: 6 errored with the skill |', out)
        rc, out = self.check(self.report({first: (side(2, 7, 1), side(0, 1, 9))}))
        self.assertEqual(rc, 1)
        self.assertIn('| not shown: 1 errored without the skill, 9 errored with the skill |', out)
        self.assertIn(f'{len(self.batch["cases"]) - 1} of {len(self.batch["cases"])} cases met the bar.', out)

    def test_a_report_that_is_not_the_batchs_is_refused(self):
        first = sorted(self.batch['cases'])[0]
        other = {**self.batch['cases'][first], 'identity': '0' * 64}
        for name, kw, want in [
            ('another model', {'model': 'gpt-other'}, "model: the report has 'gpt-other'"),
            ('another CLI', {'vendor_version': 'codex-cli 0.178.0'}, 'vendor_version'),
            ('another vendor', {'vendor': 'claude'}, 'vendor'),
            ('fewer runs', {'runs_per_case': 5}, 'runs_per_case'),
            ('the follow rate', {'evaluator': 'follow-rate'}, 'evaluator'),
            ('a catalog', {'mode': 'catalog'}, 'mode'),
            ('interrupted', {'interrupted': True}, 'the run was interrupted'),
            ('cases changed while it ran', {'sources_unchanged': False}, 'the cases changed while the run ran'),
            ('started before it was named', {'started_at': '2026-12-15T23:59:59.000000Z'}, 'not after the batch was named'),
        ]:
            with self.subTest(name):
                rc, out = self.check(self.report(**kw))
                self.assertEqual(rc, 2)
                self.assertIn('Not a measurement of this batch:', out)
                self.assertIn(want, out)
                self.assertNotIn('| Case |', out)
        out_dir = self.report()
        report = json.loads((out_dir / 'report.json').read_text())
        report['cases'][0].update(other)
        report['cases'][0]['id'] = first
        (out_dir / 'report.json').write_text(json.dumps(report))
        rc, out = self.check(out_dir)
        self.assertEqual(rc, 2)
        self.assertIn(f"{report['cases'][0]['id']}: its content is not the batch's", out)
        # A case missing, a case short of runs, a shared file changed.
        report['cases'][0]['identity'] = self.batch['cases'][first]['identity']
        dropped = report['cases'].pop()
        report['cases'][0]['without']['runs'] = report['cases'][0]['without']['runs'][:9]
        (out_dir / 'report.json').write_text(json.dumps(report))
        evals = next(iter(self.sources))
        changed = {**self.sources, evals: {**self.sources[evals], 'post-check.py': {'sha256': 'y', 'mode': 420, 'link': None}}}
        for name in ('source-before.json', 'source-after.json'):
            (out_dir / name).write_text(json.dumps(changed))
        rc, out = self.check(out_dir)
        self.assertEqual(rc, 2)
        self.assertIn(f"{dropped['id']}: in the batch, not run", out)
        self.assertIn(f"{first}: 9 runs without the skill, not 10", out)
        self.assertIn(f"{evals}/post-check.py: not the batch's", out)

    def test_the_gap_is_the_evaluators_own(self):
        w, wo = outcome.tally(side(9, 1)['runs']), outcome.tally(side(3, 7)['runs'])
        self.assertAlmostEqual(outcome.gap([(w, wo)])['value'], 0.6)

    def test_an_unreadable_batch_exits_2(self):
        bad = self.dir / 'bad.json'
        bad.write_text('{"kind": "other"}')
        with contextlib.redirect_stderr(io.StringIO()) as err:
            rc = calibrate.main(['status', str(bad)])
        self.assertEqual(rc, 2)
        self.assertIn('is not a calibration batch', err.getvalue())


if __name__ == '__main__':
    unittest.main()
