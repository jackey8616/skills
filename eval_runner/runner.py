"""What both evaluators share: their command line, the cases they select,
running those cases one or several at once, an interruption, and report.json.

Each evaluator is a `Rate`: the runs a case takes by default, which cases it
selects, how it runs one, what a run that never ran or couldn't is, and how
its report sums the runs. follow_rate_evaluator.py and
complete_rate_evaluator.py at the repo root each hand theirs to `main`.
"""
import argparse
import concurrent.futures
import datetime
import json
import subprocess
import threading
import time
from pathlib import Path

from .core import discover, manifest
from .pins import BACKEND_VERSIONS
from .process import resume, stop_all, version

VENDORS = ('claude', 'codex')
# The exit status of an interrupted evaluator, as a shell gives a Ctrl-C'd one.
INTERRUPTED = 130


class Rate:
    """One evaluator. Subclasses fill in each method."""
    name = ''        # 'follow-rate' or 'complete-rate'
    runs = 1         # runs of each case, by default
    description = ''
    model_help = 'the model under test'

    def select(self, cases):
        return cases

    def catalog_reasons(self, case, vendor):
        """Why the case can't run on `vendor`, as --catalog lists it."""
        return []

    def execute(self, case, repo, dest, runs, model, vendor):
        """The case's runs: a dict with at least `runs`."""
        raise NotImplementedError

    def unable(self, case, category, reason):
        """A run that never ran (category not_run) or couldn't be judged."""
        raise NotImplementedError

    def header(self, vendor):
        """Fields of report.json beyond the ones every report has."""
        return {}

    def summarize(self, cases):
        raise NotImplementedError

    def status(self, run):
        return run['status']

    def exit_status(self, report):
        """0, 1 for a run that failed or missed, 2 for one that couldn't be judged."""
        raise NotImplementedError


def main(rate, argv=None):
    parser = argparse.ArgumentParser(description=rate.description, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('selection', nargs='?', default='skills',
                        help='an existing case, a skill\'s eval directory, or skills/ (default)')
    parser.add_argument('--vendor', choices=VENDORS, default='claude',
                        help='claude runs Claude Code, codex runs Codex through its app-server (default claude)')
    parser.add_argument('--output', type=Path, required=True, help='a new directory outside the repository')
    parser.add_argument('--catalog', action='store_true',
                        help='list the cases it would run and their runs, with no model call')
    parser.add_argument('--runs', type=int, default=rate.runs,
                        help=f'runs of each case, 1 to 50 (default {rate.runs})')
    parser.add_argument('--concurrency', '-j', type=int, default=1,
                        help='cases run at once, 1 to 8; each keeps its own directory, and the report keeps selection order')
    parser.add_argument('--model', help=rate.model_help)
    args = parser.parse_args(argv)
    repo = Path(__file__).resolve().parent.parent
    output = args.output.resolve()
    if output == repo or repo in output.parents or output.exists():
        parser.error('--output must be a new directory outside repository')
    if not 1 <= args.runs <= 50:
        parser.error('--runs must be between 1 and 50')
    if not 1 <= args.concurrency <= 8:
        parser.error('--concurrency must be between 1 and 8')
    if not discover(repo, args.selection):
        parser.error('selection contains no scoped case.yaml files')
    cases = rate.select(discover(repo, args.selection))
    output.mkdir(parents=True)
    before = {str(p.relative_to(repo)): manifest(p) for p in repo.glob('skills/*/tests/evals')}
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip()
    started = time.monotonic()
    report = {'schema_version': 2, 'evaluator': rate.name, 'vendor': args.vendor,
              'vendor_version': version(args.vendor), 'revision': revision, 'runs_per_case': args.runs,
              'selection': args.selection, 'mode': 'catalog' if args.catalog else 'run', 'model': args.model,
              'started_at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
              **rate.header(args.vendor), 'interrupted': False, 'cases': []}
    (output / 'source-before.json').write_text(json.dumps(before, indent=2) + '\n')

    def write():
        report['summary'] = rate.summarize(report['cases'])
        report['duration_seconds'] = round(time.monotonic() - started, 3)
        (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')

    def runs_of(case, category, reason):
        return [rate.unable(case, category, reason) for _ in range(args.runs)]

    for case in cases:
        report['cases'].append({'id': case['id'], 'identity': case['identity'], 'skills': case['skills'],
                                'vendor': args.vendor, 'vendor_version': report['vendor_version'],
                                'revision': revision, 'runs_per_case': args.runs, 'settings': case['settings'],
                                'model': args.model, 'runs': runs_of(case, 'not_run', 'Execution pending')})
    write()
    halted = threading.Event()

    def run_case(number, case):
        """One case's record and whether an interruption stopped it, or None
        for a case not started because an interruption came first."""
        if halted.is_set():
            return None
        record = dict(report['cases'][number])
        interrupted = False
        if args.catalog:
            reasons = rate.catalog_reasons(case, args.vendor)
            record['runs'] = runs_of(case, 'not_run', '; '.join(reasons) or 'Catalog only; execution not requested')
            return record, False
        dest = output / f'case-{number:03d}'
        dest.mkdir()
        try:
            if report['vendor_version'] != BACKEND_VERSIONS[args.vendor]:
                raise ValueError(f"Unsupported {args.vendor} version {report['vendor_version']}; "
                                 f"the measured adapter requires {BACKEND_VERSIONS[args.vendor]}")
            record.update(rate.execute(case, repo, dest, args.runs, args.model, args.vendor))
            if len(record['runs']) != args.runs:
                raise ValueError(f"The adapter returned {len(record['runs'])} runs, not {args.runs}")
        except KeyboardInterrupt:
            halted.set()
            interrupted = True
            record['runs'] = runs_of(case, 'execution', 'Interrupted by operator')
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            record['runs'] = runs_of(case, 'execution', str(exc))
        return record, interrupted

    write_lock = threading.Lock()

    def record_case(number, record):
        for result in record['runs']:
            result.setdefault('execution_model', None)
            result.setdefault('duration_seconds', None)
            result.setdefault('usage', None)
        with write_lock:
            report['cases'][number] = record
            write()
        if args.catalog:
            print(f"{record['id']}: {len(record['runs'])} runs", flush=True)
        else:
            print(f"{record['id']}: {', '.join(rate.status(r) for r in record['runs'])}", flush=True)

    if args.concurrency == 1 or args.catalog:
        for number, case in enumerate(cases):
            result = None
            try:
                result = run_case(number, case)
                record_case(number, result[0])
            except KeyboardInterrupt:
                # A Ctrl-C outside the case's execution, while it is stored
                # say: a finished case keeps its result, else it was running.
                if result is None:
                    result = (dict(report['cases'][number], runs=runs_of(case, 'execution', 'Interrupted by operator')), True)
                record_case(number, result[0])
                halted.set()
                break
            if result[1]:
                break
    else:
        # Cases run on worker threads; a terminal's Ctrl-C reaches only this
        # thread, which stops every child and records each case it caught
        # running as interrupted. Cases not yet started stay pending.
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency)
        futures = {pool.submit(run_case, number, case): number for number, case in enumerate(cases)}
        stopped = False
        recorded = set()
        try:
            for future in concurrent.futures.as_completed(futures):
                if future.result() is None:
                    recorded.add(future)
                    continue
                record, interrupted = future.result()
                record_case(futures[future], record)
                # Only once stored: a Ctrl-C while storing leaves it to the
                # stop below, which stores its result again.
                recorded.add(future)
                if interrupted:
                    stopped = True
                    break
        except KeyboardInterrupt:
            stopped = True
        if stopped:
            halted.set()
            running = [f for f in futures if not f.done()]
            for future in running:
                future.cancel()
            stop_all()
            pool.shutdown(wait=True)
            resume()
            for future in futures:
                if future in recorded or future.cancelled() or future.result() is None:
                    continue
                number = futures[future]
                if future in running:
                    record = dict(report['cases'][number], runs=runs_of(cases[number], 'execution', 'Interrupted by operator'))
                else:
                    # Finished before the stop, but not yet yielded to this
                    # thread: its result is the one it finished with.
                    record = future.result()[0]
                record_case(number, record)
        else:
            pool.shutdown(wait=True)
    after = {str(p.relative_to(repo)): manifest(p) for p in repo.glob('skills/*/tests/evals')}
    (output / 'source-after.json').write_text(json.dumps(after, indent=2) + '\n')
    report['sources_unchanged'] = before == after
    report['interrupted'] = halted.is_set()
    write()
    print(json.dumps({k: v for k, v in report['summary'].items() if not k.endswith('definition')}))
    print(f"Report: {output / 'report.json'}")
    if report['interrupted']:
        return INTERRUPTED
    if before != after:
        return 2
    if args.catalog:
        return 0
    return rate.exit_status(report)
