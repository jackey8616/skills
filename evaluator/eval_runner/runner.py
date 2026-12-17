"""What both evaluators share: their command line, the cases they select,
running those cases' runs one or several at once, an interruption, and
report.json.

Each evaluator is a `Rate`: the runs a case takes by default, which cases it
selects, the sides it runs each one on, how it runs one run, the fields a
case's record holds beside its runs, what a run that never ran or couldn't
is, and how its report sums the runs.

A run is what runs at once, is interrupted, kept or left pending on its own:
each run of a case, or, for a rate with sides (the complete rate's without
and with the skill), each run of each side of a case. --concurrency counts
runs: a run holds its slot from the moment it starts, before it sets up
what is its own (its directory, a copy of the skills, a case's scaffold),
through its agent, to the end of the last judge it starts once that agent
ends. They start in selection order, each case's sides in the rate's order,
each side's runs in run order, and the report keeps that order whatever
order they finish in.
A case's record holds its runs, or each side's runs under the side's name;
report.json is rewritten each time a run finishes, and one line is printed
for a case, or a side of one, when its last run has. Each run writes only
under its own case-NNN[-side]/run-N/, but agy's without the skill: it lives
in a directory of its own under EVAL_AGY_RUNS_DIR, and is moved there when it
ends. follow_rate_evaluator.py and complete_rate_evaluator.py beside this
package, in evaluator/, each hand theirs to `main`.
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

from . import agy_cli
from .core import discover, manifest
from .pins import BACKEND_VERSIONS
from .process import machine_refusals, resume, stop_all, version

VENDORS = ('claude', 'codex', 'agy')
# The exit status of an interrupted evaluator, as a shell gives a Ctrl-C'd one.
INTERRUPTED = 130


class Rate:
    """One evaluator. Subclasses fill in each method."""
    name = ''        # 'follow-rate' or 'complete-rate'
    runs = 1         # runs of each case, by default
    # The sides each case runs on, each with runs and a record of its own
    # under the case; (None,) for none, the case's record its runs.
    sides = (None,)
    description = ''
    model_help = 'the model under test'

    def select(self, cases):
        return cases

    def catalog_reasons(self, case, vendor):
        """Why the case can't run on `vendor`, as --catalog lists it."""
        return []

    def run(self, case, repo, dest, number, model, vendor, side=None):
        """The case's run `number`, from 1, on `side` for a rate with sides:
        its record. What it leaves lies under dest/run-<number>, dest being
        the case's directory, or its side's, and it writes nowhere else, but
        for agy's without the skill: see the top of this file. A rate with no
        sides is never passed one."""
        raise NotImplementedError

    def fields(self, case, runs, vendor, side=None):
        """The fields of a case's record, or its side's, beside its runs,
        read from those runs in run order."""
        return {}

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
                        help='claude runs Claude Code, codex runs Codex through its app-server, agy runs Antigravity CLI, '
                             'on macOS only (default claude)')
    parser.add_argument('--output', help=('the new directory to write into, a relative path under $TMPDIR, which must be '
                                          'set and lie outside the repository (default output/<UTC timestamp>)'))
    parser.add_argument('--catalog', action='store_true',
                        help='list the cases it would run and their runs, with no model call; writes nothing')
    parser.add_argument('--runs', type=int, default=rate.runs,
                        help=f'runs of each case, 1 to 50 (default {rate.runs})')
    parser.add_argument('--concurrency', '-j', type=int, default=1,
                        help=('the most runs alive at once, 1 to 8: ' +
                              ('each run of each case, with the judges it starts once its agent ends,'
                               if rate.sides == (None,) else 'each run of each side of each case') +
                              ' is one; each run keeps its own directory, and the report keeps selection and run order'))
    parser.add_argument('--model', help=rate.model_help)
    args = parser.parse_args(argv)
    repo = Path(__file__).resolve().parents[2]
    # Every run's output lies under $TMPDIR, where a Codex or agy run without
    # the skill is denied every other run's (codex_app.denied); a catalog writes
    # nothing, so needs none.
    output = None if args.catalog else output_dir(parser, repo, args.output)
    # What bench.py checks of agy before a billed run, but for its version,
    # which makes every run unable, and its sign-in, which each run checks.
    if output and args.vendor == 'agy' and (
            refused := agy_cli.refusals(repo, 'without' in rate.sides, output) + machine_refusals(repo)):
        parser.error('; '.join(refused))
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
    if args.vendor == 'agy':
        # Read as every agy process runs, in a private HOME: not for a
        # catalog, which writes nothing.
        vendor_version = agy_cli.version() if output else None
    else:
        vendor_version = version(args.vendor)
    report = {'schema_version': 2, 'evaluator': rate.name, 'vendor': args.vendor,
              'vendor_version': vendor_version, 'revision': revision, 'runs_per_case': args.runs,
              'concurrency': args.concurrency, 'selection': args.selection, 'mode': 'catalog' if args.catalog else 'run', 'model': args.model,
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
    # Each case, or each side of each case, each case's sides in order: its
    # runs are kept together, and a line is printed when the last finishes.
    groups = [(number, case, side) for number, case in enumerate(cases) for side in sides]
    # What runs at once, is interrupted, kept or left pending on its own:
    # each run of each group, the groups in order, each group's runs in order.
    units = [(group, run) for group in range(len(groups)) for run in range(1, args.runs + 1)]
    write()
    halted = threading.Event()

    def record_of(group):
        """The group's record as it stands: the case's, or its side's."""
        number, _, side = groups[group]
        return report['cases'][number] if side is None else report['cases'][number][side]

    def name_of(group):
        number, _, side = groups[group]
        return report['cases'][number]['id'] + ('' if side is None else f' ({side} the skill)')

    def tidy(runs):
        for result in runs:
            result.setdefault('execution_model', None)
            result.setdefault('duration_seconds', None)
            result.setdefault('usage', None)
        return runs

    def run_one(unit):
        """(one run's record, whether an interruption stopped it, whether
        the rate returned it), or None for a run not started because an
        interruption came first."""
        if halted.is_set():
            return None
        group, run = units[unit]
        number, case, side = groups[group]
        try:
            dest = output / (f'case-{number:03d}' if side is None else f'case-{number:03d}-{side}')
            dest.mkdir(exist_ok=True)
            if report['vendor_version'] != BACKEND_VERSIONS[args.vendor]:
                raise ValueError(f"Unsupported {args.vendor} version {report['vendor_version']}; "
                                 f"the measured adapter requires {BACKEND_VERSIONS[args.vendor]}")
            more = () if side is None else (side,)
            return rate.run(case, repo, dest, run, args.model, args.vendor, *more), False, True
        except KeyboardInterrupt:
            halted.set()
            return rate.unable(case, 'execution', 'Interrupted by operator'), True, False
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            return rate.unable(case, 'execution', str(exc)), False, False

    write_lock = threading.Lock()
    # The runs stored of each group, and the groups whose line is printed.
    stored = {group: set() for group in range(len(groups))}
    printed = set()

    def record_run(unit, got):
        """Store a run, as run_one gives it, in its group's record, in its
        place, and rewrite the report: with the group's fields read again
        when the rate returned the run, and the group's line printed once
        each of its runs is stored."""
        result, _, returned = got
        group, run = units[unit]
        _, case, side = groups[group]
        tidy([result])
        with write_lock:
            record = record_of(group)
            record['runs'][run - 1] = result
            if returned:
                record.update(rate.fields(case, record['runs'], args.vendor, *(() if side is None else (side,))))
            stored[group].add(run)
            write()
            done = len(stored[group]) == args.runs and group not in printed
            printed.update([group] if done else [])
        if done:
            print(f"{name_of(group)}: {', '.join(rate.status(r) for r in record['runs'])}", flush=True)

    def interrupted_run(unit):
        return rate.unable(groups[units[unit][0]][1], 'execution', 'Interrupted by operator'), True, False

    if args.catalog:
        # Nothing runs: each group's runs are recorded as not run, and why.
        for group, (_, case, _) in enumerate(groups):
            reasons = rate.catalog_reasons(case, args.vendor)
            record_of(group)['runs'] = tidy(runs_of(case, 'not_run', '; '.join(reasons) or 'Catalog only; execution not requested'))
            write()
            print(f"{name_of(group)}: {len(record_of(group)['runs'])} runs", flush=True)
    elif args.concurrency == 1:
        for unit in range(len(units)):
            got = None
            try:
                got = run_one(unit)
                record_run(unit, got)
            except KeyboardInterrupt:
                # A Ctrl-C outside the run's execution, while it is stored
                # say: a finished run keeps its result, else it was running.
                record_run(unit, got or interrupted_run(unit))
                halted.set()
                break
            if got[1]:
                break
    else:
        # Runs go to worker threads; a terminal's Ctrl-C reaches only this
        # thread, which stops every child and records each run it caught
        # running as interrupted. Runs not yet started stay pending.
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency)
        futures = {pool.submit(run_one, unit): unit for unit in range(len(units))}
        stopped = False
        recorded = set()
        try:
            for future in concurrent.futures.as_completed(futures):
                if future.result() is None:
                    recorded.add(future)
                    continue
                record_run(futures[future], future.result())
                # Only once stored: a Ctrl-C while storing leaves it to the
                # stop below, which stores its result again.
                recorded.add(future)
                if future.result()[1]:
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
                    # Running when the stop came: interrupted, whatever it
                    # returned once its children were stopped.
                    record_run(unit, interrupted_run(unit))
                else:
                    # Finished before the stop, but not yet yielded to this
                    # thread: its result is the one it finished with.
                    record_run(unit, future.result())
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
