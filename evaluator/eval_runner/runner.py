"""What both evaluators share: their command line, the cases they select,
running those cases one or several at once, an interruption, and report.json.

Each evaluator is a `Rate`: the runs a case takes by default, which cases it
selects, the sides it runs each one on, how it runs one, what a run that
never ran or couldn't is, and how its report sums the runs.

A unit is what runs at once, is interrupted, kept or left pending on its
own: a case, or, for a rate with sides (the complete rate's without and with
the skill), each side of a case, in selection order, each case's sides in
the rate's order. A case's record then holds each side's runs under the
side's name. follow_rate_evaluator.py and
complete_rate_evaluator.py beside this package, in evaluator/, each hand theirs to `main`.
"""
import argparse
import concurrent.futures
import datetime
import json
import os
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
    # The sides each case runs on, each a unit of its own and a record of its
    # own under the case; (None,) for none, the case's record its runs.
    sides = (None,)
    description = ''
    model_help = 'the model under test'

    def select(self, cases):
        return cases

    def catalog_reasons(self, case, vendor):
        """Why the case can't run on `vendor`, as --catalog lists it."""
        return []

    def execute(self, case, repo, dest, runs, model, vendor, side=None):
        """The case's runs, on `side` for a rate with sides: a dict with at
        least `runs`. A rate with no sides is never passed one."""
        raise NotImplementedError

    def unable(self, case, category, reason):
        """A run that never ran (category not_run) or couldn't be judged."""
        raise NotImplementedError

    def header(self, vendor):
        """Fields of report.json beyond the ones every report has."""
        return {}

    def summarize(self, cases):
        raise NotImplementedError

    def compare(self, cases):
        """The comparison between a case's sides that report.json records
        beside the summary, writing each case's into it: None for a rate
        whose cases have no sides."""
        return None

    def status(self, run):
        return run['status']

    def exit_status(self, report):
        """0, 1 for a run that failed or missed, 2 for one that couldn't be judged."""
        raise NotImplementedError


def brief(summary, sides=()):
    """A summary as the evaluator prints it: its definitions left out, and
    each side's summary's."""
    return {k: brief(v) if k in sides and isinstance(v, dict) else v
            for k, v in summary.items() if not k.endswith('definition')}


def output_dir(parser, repo, name):
    """The directory --output names: `name`, a relative path, under $TMPDIR,
    which must be set and lie outside the repository, else output/<UTC
    timestamp>; never one that exists or climbs out of $TMPDIR."""
    tmp = os.environ.get('TMPDIR')
    if not tmp:
        parser.error('TMPDIR is not set: every run writes under $TMPDIR (only --catalog, which writes nothing, runs without it)')
    tmp = Path(tmp).resolve()
    if tmp == repo or repo in tmp.parents:
        parser.error(f'TMPDIR {tmp} lies inside the repository')
    if name is None:
        name = 'output/' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    if not name or Path(name).is_absolute():
        parser.error(f'--output {name!r} must be a relative path under $TMPDIR, not an absolute one')
    output = (tmp / name).resolve()
    if tmp not in output.parents:
        parser.error(f'--output {name!r} climbs out of $TMPDIR {tmp}')
    if output.exists():
        parser.error(f'--output {name!r} exists under $TMPDIR: {output}')
    return output


def main(rate, argv=None):
    parser = argparse.ArgumentParser(description=rate.description, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('selection', nargs='?', default='skills',
                        help='an existing case, a skill\'s eval directory, or skills/ (default)')
    parser.add_argument('--vendor', choices=VENDORS, default='claude',
                        help='claude runs Claude Code, codex runs Codex through its app-server (default claude)')
    parser.add_argument('--output', help=('the new directory to write into, a relative path under $TMPDIR, which must be '
                                          'set and lie outside the repository (default output/<UTC timestamp>)'))
    parser.add_argument('--catalog', action='store_true',
                        help='list the cases it would run and their runs, with no model call; writes nothing')
    parser.add_argument('--runs', type=int, default=rate.runs,
                        help=f'runs of each case, 1 to 50 (default {rate.runs})')
    parser.add_argument('--concurrency', '-j', type=int, default=1,
                        help=('cases run at once, 1 to 8; each keeps its own directory, and the report keeps selection order'
                              if rate.sides == (None,) else
                              "cases' sides run at once, 1 to 8; each keeps its own directory, and the report keeps "
                              'selection order'))
    parser.add_argument('--model', help=rate.model_help)
    args = parser.parse_args(argv)
    repo = Path(__file__).resolve().parents[2]
    # Every run's output lies under $TMPDIR, where a Codex run without the
    # skill is denied every other run's (codex_app.denied); a catalog writes
    # nothing, so needs none.
    output = None if args.catalog else output_dir(parser, repo, args.output)
    if not 1 <= args.runs <= 50:
        parser.error('--runs must be between 1 and 50')
    if not 1 <= args.concurrency <= 8:
        parser.error('--concurrency must be between 1 and 8')
    if not discover(repo, args.selection):
        parser.error('selection contains no scoped case.yaml files')
    cases = rate.select(discover(repo, args.selection))
    if output:
        output.mkdir(parents=True)
    before = {str(p.relative_to(repo)): manifest(p) for p in repo.glob('skills/*/tests/evals')}
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip()
    started = time.monotonic()
    report = {'schema_version': 2, 'evaluator': rate.name, 'vendor': args.vendor,
              'vendor_version': version(args.vendor), 'revision': revision, 'runs_per_case': args.runs,
              'selection': args.selection, 'mode': 'catalog' if args.catalog else 'run', 'model': args.model,
              'started_at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
              **rate.header(args.vendor), 'interrupted': False, 'cases': []}
    if output:
        (output / 'source-before.json').write_text(json.dumps(before, indent=2) + '\n')

    def write():
        report['summary'] = rate.summarize(report['cases'])
        comparison = rate.compare(report['cases'])
        if comparison is not None:
            report['gap'] = comparison
        report['duration_seconds'] = round(time.monotonic() - started, 3)
        if output:
            (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')

    def runs_of(case, category, reason):
        return [rate.unable(case, category, reason) for _ in range(args.runs)]

    sides = rate.sides
    for case in cases:
        record = {'id': case['id'], 'identity': case['identity'], 'skills': case['skills'],
                  'vendor': args.vendor, 'vendor_version': report['vendor_version'],
                  'revision': revision, 'runs_per_case': args.runs, 'settings': case['settings'],
                  'model': args.model}
        pending = lambda case=case: {'runs': runs_of(case, 'not_run', 'Execution pending')}
        if sides == (None,):
            record.update(pending())
        else:
            record.update({side: pending() for side in sides})
        report['cases'].append(record)
    # What runs at once, is interrupted, kept or left pending on its own:
    # each case, or each side of each case, each case's sides in order.
    units = [(number, case, side) for number, case in enumerate(cases) for side in sides]
    write()
    halted = threading.Event()

    def slot(unit):
        """The unit's record as it stands: the case's, or its side's."""
        number, _, side = units[unit]
        return report['cases'][number] if side is None else report['cases'][number][side]

    def name_of(unit):
        number, _, side = units[unit]
        return report['cases'][number]['id'] + ('' if side is None else f' ({side} the skill)')

    def run_case(unit):
        """One unit's record and whether an interruption stopped it, or None
        for a unit not started because an interruption came first."""
        if halted.is_set():
            return None
        number, case, side = units[unit]
        record = dict(slot(unit))
        interrupted = False
        if args.catalog:
            reasons = rate.catalog_reasons(case, args.vendor)
            record['runs'] = runs_of(case, 'not_run', '; '.join(reasons) or 'Catalog only; execution not requested')
            return record, False
        dest = output / (f'case-{number:03d}' if side is None else f'case-{number:03d}-{side}')
        dest.mkdir()
        try:
            if report['vendor_version'] != BACKEND_VERSIONS[args.vendor]:
                raise ValueError(f"Unsupported {args.vendor} version {report['vendor_version']}; "
                                 f"the measured adapter requires {BACKEND_VERSIONS[args.vendor]}")
            more = () if side is None else (side,)
            record.update(rate.execute(case, repo, dest, args.runs, args.model, args.vendor, *more))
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

    def record_case(unit, record):
        number, _, side = units[unit]
        for result in record['runs']:
            result.setdefault('execution_model', None)
            result.setdefault('duration_seconds', None)
            result.setdefault('usage', None)
        with write_lock:
            if side is None:
                report['cases'][number] = record
            else:
                report['cases'][number] = {**report['cases'][number], side: record}
            write()
        if args.catalog:
            print(f"{name_of(unit)}: {len(record['runs'])} runs", flush=True)
        else:
            print(f"{name_of(unit)}: {', '.join(rate.status(r) for r in record['runs'])}", flush=True)

    def interrupted_record(unit):
        return dict(slot(unit), runs=runs_of(units[unit][1], 'execution', 'Interrupted by operator'))

    if args.concurrency == 1 or args.catalog:
        for unit in range(len(units)):
            result = None
            try:
                result = run_case(unit)
                record_case(unit, result[0])
            except KeyboardInterrupt:
                # A Ctrl-C outside the unit's execution, while it is stored
                # say: a finished unit keeps its result, else it was running.
                if result is None:
                    result = (interrupted_record(unit), True)
                record_case(unit, result[0])
                halted.set()
                break
            if result[1]:
                break
    else:
        # Units run on worker threads; a terminal's Ctrl-C reaches only this
        # thread, which stops every child and records each unit it caught
        # running as interrupted. Units not yet started stay pending.
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency)
        futures = {pool.submit(run_case, unit): unit for unit in range(len(units))}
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
                unit = futures[future]
                if future in running:
                    record = interrupted_record(unit)
                else:
                    # Finished before the stop, but not yet yielded to this
                    # thread: its result is the one it finished with.
                    record = future.result()[0]
                record_case(unit, record)
        else:
            pool.shutdown(wait=True)
    after = {str(p.relative_to(repo)): manifest(p) for p in repo.glob('skills/*/tests/evals')}
    if output:
        (output / 'source-after.json').write_text(json.dumps(after, indent=2) + '\n')
    report['sources_unchanged'] = before == after
    report['interrupted'] = halted.is_set()
    write()
    print(json.dumps(brief(report['summary'], rate.sides)))
    if output:
        print(f"Report: {output / 'report.json'}")
    else:
        # A catalog's report, which it writes nowhere: its last line.
        print(json.dumps(report))
    if report['interrupted']:
        return INTERRUPTED
    if before != after:
        return 2
    if args.catalog:
        return 0
    return rate.exit_status(report)
