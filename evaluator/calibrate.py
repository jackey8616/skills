#!/usr/bin/env python3
"""Calibrate the complete rate's cases: name a validation batch before it
runs, and judge the report it makes against what was named.

    python3 evaluator/calibrate.py designate --model <id> [--vendor codex] [--runs 10] [--at-most 6] [selection]
    python3 evaluator/calibrate.py status <batch.json>
    python3 evaluator/calibrate.py check <batch.json> <report dir>

designate prints, as JSON, the batch: the model, the vendor and the CLI
version eval_runner/pins.py pins for it, the runs a side, the most runs
without the skill a case may reach, and each case complete_rate_evaluator.py
would run on the selection (default skills): its id, its content identity
(the identity report.json records, over every file in its folder but the
bytecode in __pycache__/) and its skills' identities, and, for each skill's tests/evals/, the files directly in
it (post-check.py, complete-rate-retired.txt and the rest) that its cases
share. It runs no model and writes no file. Save it, before any run, where
the batch's record keeps it.

status compares a saved batch with the cases as they are now: `unchanged`,
exit 0, or each difference, exit 2. Run it before the batch runs.

check reads the report directory a complete_rate_evaluator.py run wrote
(report.json, source-before.json and source-after.json) and prints, in
Markdown, each case's two sides: runs, reached, errors and rate, its gap,
negative ones kept, and whether it met the batch's bar. It refuses a report
that is not a measurement of the batch: another evaluator, vendor, model, CLI
version or number of runs, a run in catalog mode or interrupted, one that
started before the batch was named, cases that changed while it ran, or any
case, skill or shared file whose content differs from the batch's. A case
meets the bar only with every run on both sides checked, none errored, and at
most --at-most of the runs without the skill reaching the outcome: an errored
run, on either side, is neither dropped nor counted as missed, and leaves the
case not shown. The runs with the skill have no score to reach: a low rate,
or a negative gap, is shown and kept.

Exit status: 0 when the report is the batch's and every case met the bar, 1
when it is the batch's and a case didn't, or isn't shown, 2 when it isn't
the batch's, or a file can't be read.
"""
import argparse
import datetime
import json
import sys
from pathlib import Path

from eval_runner import outcome
from eval_runner.complete import CompleteRate
from eval_runner.core import discover, identity, manifest
from eval_runner.pins import BACKEND_VERSIONS

REPO = Path(__file__).resolve().parents[1]
KIND = 'complete-rate-calibration-batch'


def shared(evals):
    """The files directly in a skill's tests/evals/, which its cases share."""
    return {k: v for k, v in manifest(evals).items() if '/' not in k}


def contents(repo, selection):
    cases = CompleteRate().select(discover(repo, selection))
    evals = sorted({str(c['path'].parent.relative_to(repo)) for c in cases})
    return ({c['id']: {'identity': c['identity'], 'skills': c['skills']} for c in cases},
            {e: shared(repo / e) for e in evals})


def designate(repo, args):
    cases, files = contents(repo, args.selection)
    if not cases:
        raise SystemExit(f'calibrate: no case with an outcome check under {args.selection}')
    batch = {'kind': KIND, 'schema_version': 1,
             'designated_at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
             'vendor': args.vendor, 'vendor_version': BACKEND_VERSIONS[args.vendor], 'model': args.model,
             'runs_per_side': args.runs, 'without_reached_at_most': args.at_most,
             'selection': args.selection, 'cases': cases, 'shared': files}
    batch['identity'] = identity({k: batch[k] for k in ('vendor', 'vendor_version', 'model', 'runs_per_side',
                                                         'without_reached_at_most', 'cases', 'shared')})
    return batch


def load_batch(path):
    batch = json.loads(Path(path).read_text())
    if batch.get('kind') != KIND:
        raise ValueError(f'{path} is not a calibration batch')
    return batch


def differences(batch, cases, files):
    """What differs between the batch's cases and shared files and these."""
    out = []
    for case in sorted(set(batch['cases']) | set(cases)):
        want, got = batch['cases'].get(case), cases.get(case)
        if want is None:
            out.append(f'{case}: not in the batch')
        elif got is None:
            out.append(f'{case}: in the batch, not run')
        elif want['identity'] != got['identity']:
            out.append(f'{case}: its content is not the batch\'s')
        elif want['skills'] != got['skills']:
            out.append(f'{case}: its skills are not the batch\'s')
    for evals in sorted(set(batch['shared']) | set(files)):
        want, got = batch['shared'].get(evals, {}), files.get(evals, {})
        for name in sorted(set(want) | set(got)):
            if want.get(name) != got.get(name):
                out.append(f'{evals}/{name}: not the batch\'s')
    return out


def status(repo, path):
    batch = load_batch(path)
    found = differences(batch, *contents(repo, batch['selection']))
    print('\n'.join(found) if found else f'unchanged: batch {batch["identity"][:12]}, {len(batch["cases"])} cases')
    return 2 if found else 0


def report_problems(batch, report, before, after):
    out = []
    for key, want, got in (('evaluator', 'complete-rate', report.get('evaluator')),
                           ('mode', 'run', report.get('mode')),
                           ('vendor', batch['vendor'], report.get('vendor')),
                           ('vendor_version', batch['vendor_version'], report.get('vendor_version')),
                           ('model', batch['model'], report.get('model')),
                           ('runs_per_case', batch['runs_per_side'], report.get('runs_per_case'))):
        if want != got:
            out.append(f'{key}: the report has {got!r}, the batch {want!r}')
    if report.get('interrupted'):
        out.append('the run was interrupted')
    if not report.get('sources_unchanged') or before != after:
        out.append('the cases changed while the run ran')
    if (report.get('started_at') or '') <= batch['designated_at']:
        out.append(f'the run started at {report.get("started_at")}, not after the batch was named, '
                   f'{batch["designated_at"]}')
    cases = {c['id']: {'identity': c.get('identity'), 'skills': c.get('skills')} for c in report.get('cases', [])}
    files = {e: {k: v for k, v in m.items() if '/' not in k} for e, m in before.items() if e in batch['shared']}
    out += differences(batch, cases, files)
    for c in report.get('cases', []):
        for side in ('without', 'with'):
            if len((c.get(side) or {}).get('runs') or []) != batch['runs_per_side']:
                out.append(f'{c["id"]}: {len((c.get(side) or {}).get("runs") or [])} runs {side} the skill, '
                           f'not {batch["runs_per_side"]}')
    return out


def rate(t):
    runs, reached, errors = t
    return reached / (runs - errors) if runs > errors else None


def pct(value):
    return 'none' if value is None else f'{value * 100:.0f}%'


def points(value):
    return 'none' if value is None else f'{value * 100:+.0f} pp'


def check(path, report_dir):
    batch = load_batch(path)
    d = Path(report_dir)
    report = json.loads((d / 'report.json').read_text())
    before = json.loads((d / 'source-before.json').read_text())
    after = json.loads((d / 'source-after.json').read_text())
    problems = report_problems(batch, report, before, after)
    bar = batch['without_reached_at_most']
    lines = [f'Batch `{batch["identity"][:12]}`, named {batch["designated_at"]}: {batch["model"]} on '
             f'{batch["vendor_version"]}, {batch["runs_per_side"]} runs a side, at most {bar} of '
             f'{batch["runs_per_side"]} reached without the skill.',
             f'Report: started {report.get("started_at")}, revision `{report.get("revision")}`.', '']
    if problems:
        print('\n'.join(lines + ['Not a measurement of this batch:'] + [f'- {p}' for p in problems]))
        return 2
    lines += ['| Case | Without: reached / checked | errors | With: reached / checked | errors | Gap | Bar |',
              '| --- | --- | --- | --- | --- | --- | --- |']
    verdicts = []
    for c in sorted(report['cases'], key=lambda c: c['id']):
        wo = outcome.tally(c['without']['runs'])
        w = outcome.tally(c['with']['runs'])
        gap = outcome.gap([(w, wo)])['value']
        if wo[2] or w[2]:
            verdict = 'not shown: ' + ', '.join(f'{n} errored {s} the skill'
                                                for n, s in ((wo[2], 'without'), (w[2], 'with')) if n)
        elif wo[1] <= bar:
            verdict = 'met'
        else:
            verdict = 'not met'
        verdicts.append(verdict)
        lines.append(f'| {c["id"]} | {wo[1]} / {wo[0] - wo[2]} ({pct(rate(wo))}) | {wo[2]} | '
                     f'{w[1]} / {w[0] - w[2]} ({pct(rate(w))}) | {w[2]} | {points(gap)} | {verdict} |')
    summary = report.get('summary', {})
    overall = report.get('gap', {})
    lines += ['', 'Over every case: ' + '; '.join(
        f'{side} the skill {summary.get(side, {}).get("reached")} / {summary.get(side, {}).get("runs")} reached, '
        f'{summary.get(side, {}).get("errors")} errored' for side in ('without', 'with'))
        + f'; gap {points(overall.get("value"))} over {overall.get("shared")} of {overall.get("cases")} cases.',
        f'{sum(v == "met" for v in verdicts)} of {len(verdicts)} cases met the bar.']
    print('\n'.join(lines))
    return 0 if all(v == 'met' for v in verdicts) else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    d = sub.add_parser('designate', help='print a batch, as JSON, from the cases as they are now')
    d.add_argument('selection', nargs='?', default='skills')
    d.add_argument('--model', required=True)
    d.add_argument('--vendor', choices=sorted(BACKEND_VERSIONS), default='codex')
    d.add_argument('--runs', type=int, default=10)
    d.add_argument('--at-most', type=int, default=6)
    s = sub.add_parser('status', help='whether the cases are still the batch\'s')
    s.add_argument('batch')
    c = sub.add_parser('check', help='judge a complete rate report against the batch')
    c.add_argument('batch')
    c.add_argument('report_dir')
    args = parser.parse_args(argv)
    try:
        if args.command == 'designate':
            if not 1 <= args.runs <= 50 or not 0 <= args.at_most <= args.runs:
                parser.error('--runs must be 1 to 50, and --at-most 0 to --runs')
            print(json.dumps(designate(REPO, args), indent=2))
            return 0
        if args.command == 'status':
            return status(REPO, args.batch)
        return check(args.batch, args.report_dir)
    except (OSError, ValueError, KeyError) as e:
        print(f'calibrate: {e}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
