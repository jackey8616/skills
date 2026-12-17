"""Both evaluators schedule single runs: --concurrency counts runs, of one
case as of several, for the follow rate and the complete rate, on every
vendor. Offline: each test fakes a run at its adapter's per-run entry
point, or the CLI beneath it, and proves concurrency with a threading.Barrier
and a count of live runs, never a clock."""
import concurrent.futures
import contextlib
import io
import json
import os
import signal
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from eval_runner import process, runner
from eval_runner.complete import CompleteRate
from eval_runner.core import discover, summarize_run
from eval_runner.follow import FollowRate
from eval_runner.pins import BACKEND_VERSIONS

REPO = Path(__file__).resolve().parents[2]
AS_COMPLETED = concurrent.futures.as_completed
START = process.start
FOLLOW_CASE = 'skills/deepen/tests/evals/empty-arguments-asks'
# A case with an outcome check, so the complete rate runs it.
OUTCOME_CASE = 'skills/review-loop/tests/evals/skipping-a-test-never-passes'
# A follow rate case with a delivery grader: its runs are instrumented.
DELIVERY_CASE = 'skills/distill-loop/tests/evals/everything-answered'
sys.path.insert(0, str(REPO / 'bench'))
import bench  # noqa: E402

from test_complete import HIDDEN, STAND_IN  # noqa: E402

# Each rate on each vendor: the rate, the case it runs and its adapter's
# per-run entry point.
SETUPS = ((FollowRate, 'claude', FOLLOW_CASE, 'eval_runner.claude.one_run'),
          (FollowRate, 'codex', FOLLOW_CASE, 'eval_runner.codex_app.one_run'),
          (CompleteRate, 'claude', OUTCOME_CASE, 'eval_runner.claude_direct.one_run'),
          (CompleteRate, 'codex', OUTCOME_CASE, 'eval_runner.codex_app.one_run'),
          (FollowRate, 'agy', FOLLOW_CASE, 'eval_runner.agy_run.one_run'),
          (CompleteRate, 'agy', OUTCOME_CASE, 'eval_runner.agy_run.one_run'))


def side_of(args, kwargs):
    """The side a faked run is on, as its rate passes it: None for the
    follow rate, claude_direct's after the model, the others' by name."""
    return kwargs.get('side', args[0] if args else None)


def made_run(rate, case, side, number):
    """A run of the rate's shape that passed or reached its outcome, saying
    which it was: its side and number."""
    cost = {'usage': {'input_tokens': 10, 'cached_input_tokens': 4, 'output_tokens': 2},
            'duration_seconds': 1.5, 'execution_model': 'made-up-model', 'made_up': [side, number]}
    if rate is CompleteRate:
        return {'status': 'reached', 'outcome': {'status': 'reached'}, **cost}
    return summarize_run([{**g, 'status': 'evaluated', 'passed': True} for g in case['graders']]) | cost


def reason_of(run):
    """Why a run is unable: its own reason, else its judgments'."""
    return run.get('reason') or ' '.join(sorted({j['reason'] for j in run.get('judgments') or []}))


def shape(value):
    """A report's keys, at every depth, with the type of each value."""
    if isinstance(value, dict):
        return {k: shape(v) for k, v in value.items()}
    if isinstance(value, list):
        return [shape(v) for v in value]
    return type(value).__name__


def groups(rate, report):
    """[(case, side, its record)] in report order: a record per case, or per side of one."""
    return [(case, side, case if side is None else case[side]) for case in report['cases'] for side in rate.sides]


class FakedRuns(unittest.TestCase):
    def evaluate(self, rate, vendor, selection, target, one_run, *extra):
        """The evaluator, `one_run` faking its adapter's per-run entry point:
        its exit status, report, printed lines and output directory."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        printed = io.StringIO()
        with patch.dict(os.environ, {'TMPDIR': temp.name}), \
                patch('eval_runner.runner.version', return_value=BACKEND_VERSIONS[vendor]), \
                patch('eval_runner.agy_cli.version', return_value=BACKEND_VERSIONS['agy']), \
                patch('eval_runner.agy_cli.refusals', return_value=[]), \
                patch('eval_runner.runner.machine_refusals', return_value=[]), \
                patch(target, side_effect=one_run), contextlib.redirect_stdout(printed):
            rc = runner.main(rate(), [selection, '--vendor', vendor, *extra, '--output', 'run'])
        out = Path(temp.name, 'run')
        return rc, json.loads((out / 'report.json').read_text()), printed.getvalue().splitlines(), out


class ConcurrencyTests(FakedRuns):
    def test_four_of_one_cases_runs_at_once_never_more(self):
        for rate, vendor, selection, target in SETUPS:
            with self.subTest(rate=rate.name, vendor=vendor):
                case = discover(REPO, selection)[0]
                barrier = threading.Barrier(4, timeout=20)
                gate = threading.Condition()
                handed = threading.Event()
                live, most, started, inside, broken = [0], [0], [0], set(), []
                total = 8 * len(rate.sides)

                def handed_over(futures):
                    """The runner waits on its runs only once it has handed
                    every one to its pool."""
                    with gate:
                        handed.set()
                        gate.notify_all()
                    return AS_COMPLETED(futures)

                def pool():
                    """The threads of the pool this run is on, by the name
                    the pool gives each, '<pool>_<n>'."""
                    prefix = threading.current_thread().name.rpartition('_')[0]
                    return {t.ident for t in threading.enumerate() if t.name.rpartition('_')[0] == prefix}

                def one_run(case, repo, dest, number, model, *args, **kwargs):
                    with gate:
                        live[0] += 1
                        most[0] = max(most[0], live[0])
                        started[0] += 1
                        first = started[0] <= 4
                        inside.add(threading.get_ident())
                        gate.notify_all()
                    try:
                        if first:
                            # Passed only once four of the case's runs are alive at once.
                            barrier.wait()
                    except threading.BrokenBarrierError:
                        broken.append(number)
                    with gate:
                        # Every run stays alive until the runner has handed them all
                        # to its pool and every thread of that pool is inside one, or
                        # every run has started. The pool starts a thread for each run
                        # it takes on while none is free, so a pool of four runs four
                        # at a time, and a bigger one shows each run past four it would
                        # run beside them in the count, whatever the machine's speed.
                        if not gate.wait_for(lambda: started[0] == total or (handed.is_set() and inside >= pool()),
                                             timeout=20):
                            broken.append(number)
                        live[0] -= 1
                        inside.discard(threading.get_ident())
                        gate.notify_all()
                    return made_run(rate, case, side_of(args, kwargs), number)

                with patch('concurrent.futures.as_completed', side_effect=handed_over):
                    rc, report, _, _ = self.evaluate(rate, vendor, selection, target, one_run,
                                                     '--runs', '8', '--concurrency', '4')
                self.assertEqual(broken, [])
                self.assertEqual(most[0], 4)
                self.assertEqual(rc, 0)
                self.assertEqual(started[0], 8 * len(rate.sides))
                for _, side, record in groups(rate, report):
                    self.assertEqual([r['made_up'] for r in record['runs']], [[side, n] for n in range(1, 9)])
                self.assertEqual(case['id'], report['cases'][0]['id'])

    def test_the_report_is_the_same_at_any_concurrency(self):
        for rate, vendor, selection, target in SETUPS:
            with self.subTest(rate=rate.name, vendor=vendor):
                case = discover(REPO, selection)[0]
                reports = {}
                for concurrency in ('4', '1'):
                    fourth = threading.Event()

                    def one_run(case, repo, dest, number, model, *args, **kwargs):
                        side = side_of(args, kwargs)
                        try:
                            # At four at once, the first run finishes after the fourth.
                            if concurrency == '4' and number == 1 and side in (None, 'without'):
                                self.assertTrue(fourth.wait(20))
                            return made_run(rate, case, side, number)
                        finally:
                            if number == 4:
                                fourth.set()

                    rc, report, _, out = self.evaluate(rate, vendor, selection, target, one_run,
                                                       '--runs', '8', '--concurrency', concurrency)
                    self.assertEqual(rc, 0)
                    self.assertEqual(report['concurrency'], int(concurrency))
                    for _, side, record in groups(rate, report):
                        self.assertEqual([r['made_up'] for r in record['runs']], [[side, n] for n in range(1, 9)])
                    reports[concurrency] = (report, bench.read_report(out / 'report.json', rate.name))
                (four, (rows4, meta4)), (one, (rows1, meta1)) = reports['4'], reports['1']
                self.assertEqual(shape(four), shape(one))
                # bench.py reads the same from either.
                self.assertEqual(rows4, rows1)
                differ = ('started_at', 'duration')
                self.assertEqual({k: v for k, v in meta4.items() if k not in differ},
                                 {k: v for k, v in meta1.items() if k not in differ})
                self.assertEqual(len(rows4), len(rate.sides))
                self.assertEqual(rows4[0][3 if rate is CompleteRate else 2], 8)


class InterruptionTests(FakedRuns):
    def test_an_interruption_keeps_finished_runs_and_leaves_the_rest_interrupted_or_pending(self):
        for rate, vendor, selection, target in SETUPS:
            with self.subTest(rate=rate.name, vendor=vendor):
                case = discover(REPO, selection)[0]
                # Runs 3 and 4 start once runs 1 and 2 have finished, two at
                # once, each a child; the operator's Ctrl-C comes once both
                # children are alive.
                alive = threading.Barrier(3, timeout=20)
                children, late = [], []

                def started(argv, **kwargs):
                    child = START(argv, **kwargs)
                    alive.wait()
                    return child

                def one_run(case, repo, dest, number, model, *args, **kwargs):
                    side = side_of(args, kwargs)
                    if (side, number) in ((None, 3), (None, 4), ('without', 3), ('without', 4)):
                        children.append(process.run(['sleep', '60'], dest, dest / f'child-{number}', 120))
                    elif number > 2 or side == 'with':
                        late.append((side, number))
                    return made_run(rate, case, side, number)

                def operator():
                    alive.wait()
                    os.kill(os.getpid(), signal.SIGINT)

                threading.Thread(target=operator, daemon=True).start()
                with patch('eval_runner.process.start', side_effect=started):
                    rc, report, printed, _ = self.evaluate(rate, vendor, selection, target, one_run,
                                                           '--runs', '8', '--concurrency', '2')
                self.assertEqual(rc, runner.INTERRUPTED)
                self.assertTrue(report['interrupted'])
                self.assertEqual(late, [])
                first, *rest = groups(rate, report)
                runs = first[2]['runs']
                self.assertEqual([r['made_up'] for r in runs[:2]], [[first[1], 1], [first[1], 2]])
                self.assertEqual([r['status'] for r in runs[:2]], ['reached' if rate is CompleteRate else 'passed'] * 2)
                self.assertEqual([reason_of(r) for r in runs[2:]],
                                 ['Interrupted by operator'] * 2 + ['Execution pending'] * 4)
                for _, _, record in rest:
                    self.assertEqual({reason_of(r) for r in record['runs']}, {'Execution pending'})
                # Both children were alive when the Ctrl-C came, and stopped.
                self.assertEqual(len(children), 2)
                self.assertTrue(all(c['returncode'] != 0 for c in children), children)
                # No case or side finished, so none has its line.
                self.assertFalse([line for line in printed if line.startswith(case['id'])])


class ReportTests(FakedRuns):
    def test_the_report_is_rewritten_after_each_run_and_a_line_printed_after_a_cases_last(self):
        for rate, vendor, selection, target in ((FollowRate, 'claude', 'skills/deepen', 'eval_runner.claude.one_run'),
                                                (CompleteRate, 'codex', OUTCOME_CASE, 'eval_runner.codex_app.one_run')):
            with self.subTest(rate=rate.name):
                seen = []

                def one_run(case, repo, dest, number, model, *args, **kwargs):
                    side = side_of(args, kwargs)
                    report = json.loads((dest.parent / 'report.json').read_text())
                    finished = sum(1 for _, _, record in groups(rate, report) for r in record['runs'] if 'made_up' in r)
                    seen.append((finished, len(sys.stdout.getvalue().splitlines())))
                    return made_run(rate, case, side, number)

                rc, report, printed, _ = self.evaluate(rate, vendor, selection, target, one_run, '--runs', '3')
                self.assertEqual(rc, 0)
                names = [case['id'] + ('' if side is None else f' ({side} the skill)') for case, side, _ in groups(rate, report)]
                # Before each run, the report on disk holds every run before it,
                # and a line for each case (or side) whose last run has finished.
                self.assertEqual(seen, [(n, n // 3) for n in range(3 * len(names))])
                done = 'reached' if rate is CompleteRate else 'passed'
                self.assertEqual(printed[:len(names)], [f'{name}: {done}, {done}, {done}' for name in names])
                self.assertTrue(printed[len(names)].startswith('{'))

    def test_a_catalog_lists_each_case_or_side_once(self):
        for rate, selection in ((FollowRate, 'skills/deepen'), (CompleteRate, OUTCOME_CASE)):
            with self.subTest(rate=rate.name):
                printed = io.StringIO()
                with contextlib.redirect_stdout(printed):
                    rc = runner.main(rate(), [selection, '--catalog', '--runs', '3', '--concurrency', '4'])
                self.assertEqual(rc, 0)
                lines = printed.getvalue().splitlines()
                report = json.loads(lines[-1])
                names = [case['id'] + ('' if side is None else f' ({side} the skill)') for case, side, _ in groups(rate, report)]
                self.assertEqual(lines[:-2], [f'{name}: 3 runs' for name in names])
                self.assertEqual(report['concurrency'], 4)


def fake_plugin_eval(argv, cwd, output, timeout, env=None, stdin=None):
    """Stands in for `claude plugin eval --json`: every grader of the case
    passes, its trace under its own --output-dir."""
    name = argv[argv.index('--case') + 1]
    case = next(c for c in discover(REPO, 'skills') if c['path'].name == name)
    native = Path(argv[argv.index('--output-dir') + 1])
    native.mkdir(parents=True)
    trace = native / 'with-0.jsonl'
    trace.write_text('\n'.join(json.dumps(e) for e in (
        {'type': 'system', 'subtype': 'init', 'model': 'claude-test-model', 'cwd': str(native / 'project')},
        {'type': 'result', 'subtype': 'success', 'result': 'Done.', 'usage': {'input_tokens': 1, 'output_tokens': 1}})) + '\n')
    graders = [{'name': g['name'], 'passed': True, 'weight': g['config'].get('weight', 1), 'withOnly': False,
                'scored': True, 'explanation': 'judge votes', 'judgeVotes': [True] * 3, 'evidence': 'observed'}
               for g in case['graders']]
    Path(argv[argv.index('--json') + 1]).write_text(json.dumps({'claudeVersion': '2.1.314', 'cases': [
        {'name': name, 'arms': {'with': [{'score': 1, 'passed': True, 'error': None, 'durationSeconds': 2,
                                          'tracePath': str(trace), 'graders': graders}]}}]}))
    output.mkdir(parents=True)
    return {'returncode': 0, 'timeout': False, 'stdout': str(output / 'stdout')}


class Server:
    """Stands in for the Codex app-server, one per run: it starts a thread
    and ends the turn, writing its transport's files."""

    def __init__(self, argv, cwd, transport, env, timeout, handler):
        self.transport = Path(transport)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.transport.mkdir(parents=True, exist_ok=True)
        for name, text in (('process.json', '{}'), ('wire.jsonl', ''), ('stdout', '')):
            (self.transport / name).write_text(text)
        return False

    def initialize(self):
        pass

    def start_thread(self, params):
        return {'thread': {'id': 'root'}, 'model': 'gpt-test'}

    def request(self, method, params):
        return {'data': []} if method == 'skills/list' else {}

    def turn(self, thread, prompt):
        return {'id': 'turn'}


class DirectoryTests(unittest.TestCase):
    """Each run's files lie in its own case-NNN[-side]/run-N/, the adapters
    themselves running, with stand-ins for the CLIs beneath them."""

    def evaluate(self, rate, vendor, selection, **env):
        # By its real path, as the evaluator names it: macOS's is a link.
        temp = tempfile.TemporaryDirectory(dir=os.path.realpath(tempfile.gettempdir()))
        self.addCleanup(temp.cleanup)
        evidence = {'complete': True, 'limitations': [], 'model_calls': 1, 'root_model_calls': 1, 'last_message': 'Done.'}
        with patch.dict(os.environ, {'TMPDIR': temp.name, **{k: v(temp.name) for k, v in env.items()}}), \
                patch('eval_runner.runner.version', return_value=BACKEND_VERSIONS[vendor]), \
                patch('eval_runner.claude.run', fake_plugin_eval), \
                patch('eval_runner.codex_app.AppServer', Server), \
                patch('eval_runner.codex_app.transform', lambda *a, **k: dict(evidence)), \
                patch('eval_runner.codex_app.grade', side_effect=lambda g, *a: {**g, 'status': 'evaluated', 'passed': True}), \
                contextlib.redirect_stdout(io.StringIO()):
            rc = runner.main(rate(), [selection, '--vendor', vendor, '--runs', '3', '--concurrency', '4',
                                      '--output', 'run'])
        out = Path(temp.name, 'run')
        return rc, json.loads((out / 'report.json').read_text()), out

    def claude_env(self):
        """The stand-in `claude` the complete rate's Claude Code runs start."""
        def made(temp):
            bin_dir = Path(temp, 'bin')
            bin_dir.mkdir(exist_ok=True)
            (bin_dir / 'claude').write_text(STAND_IN)
            (bin_dir / 'claude').chmod(0o755)
            Path(temp, 'config').mkdir(exist_ok=True)
            return f"{bin_dir}{os.pathsep}{os.environ['PATH']}"
        return {'PATH': made, 'CLAUDE_CONFIG_DIR': lambda temp: str(Path(temp, 'config')),
                'FAKE_CLAUDE_LOG': lambda temp: str(Path(temp, 'claude.jsonl')),
                'FAKE_FIX_DIR': lambda temp: str(Path(__file__).parent),
                'FAKE_HIDDEN': lambda temp: json.dumps([p.read_text() for p in HIDDEN])}

    def test_each_runs_files_lie_in_its_own_directory(self):
        for rate, vendor, selection, env in ((FollowRate, 'claude', DELIVERY_CASE, {}),
                                             (FollowRate, 'codex', FOLLOW_CASE, {}),
                                             (CompleteRate, 'claude', OUTCOME_CASE, self.claude_env()),
                                             (CompleteRate, 'codex', OUTCOME_CASE, {})):
            with self.subTest(rate=rate.name, vendor=vendor):
                rc, report, out = self.evaluate(rate, vendor, selection, **env)
                self.assertFalse(report['interrupted'])
                for case, side, record in groups(rate, report):
                    dest = out / ('case-000' if side is None else f'case-000-{side}')
                    # The case's (or side's) directory holds its runs' directories, and nothing else.
                    self.assertEqual(sorted(p.name for p in dest.iterdir()), ['run-1', 'run-2', 'run-3'])
                    for number, run in enumerate(record['runs'], 1):
                        root = dest / f'run-{number}'
                        self.assertTrue(any(root.rglob('*')), root)
                        # Every path its record names lies in its own directory.
                        named = [v for k, v in run.items() if isinstance(v, str) and v.startswith(str(out))]
                        named += [run['process'][k] for k in ('stdout',) if isinstance(run.get('process'), dict)]
                        self.assertTrue(named, run.keys())
                        for path in named:
                            self.assertTrue(Path(path).is_relative_to(root), (path, root))
                    if rate is FollowRate and vendor == 'claude':
                        # Each call's own native result, process, trace and
                        # delivery files: no run's is another's.
                        for number in (1, 2, 3):
                            root = dest / f'run-{number}'
                            for name in ('native.json', 'native', 'process', 'trace.jsonl', 'source',
                                         'instrumentation.json', 'delivery-token.json', 'delivery.json'):
                                self.assertTrue((root / name).exists(), root / name)
                            self.assertIn(str(root / 'baselines'), json.loads((root / 'instrumentation.json').read_text())['wrapper'])
                        self.assertEqual(len({json.loads((dest / f'run-{n}/delivery-token.json').read_text()) for n in (1, 2, 3)}), 3)


if __name__ == '__main__':
    unittest.main()
