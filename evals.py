#!/usr/bin/env python3
"""Evaluate unchanged skill behaviour cases with Claude Code or Codex.

Run artifacts must be outside this repository. --catalog selects every case
without spending model calls; run executes supported cases and retains evidence.
A case with an outcome check, a post-check.sh and a baseline-prompt.md beside
its case.yaml (a post-check.sh alone is claude plugin eval's own), has it run
on a copy of each run's final tree, in every arm: each run's `outcome` says
whether its task was done. --outcome-runs gives those cases their own number
of runs. --ablation with-without runs each case that has an outcome check a
second time, with no skill loaded and that prompt, as
a baseline: report.json keeps its runs with the skill under `runs` and
without it under `runs_without`, the summaries under `summary` and
`summary_without`, and each arm's outcome under `outcome`. A case with no
outcome check runs no baseline: its graders ask whether the skill was
followed, which means nothing without it.
"""
import argparse
import concurrent.futures
import datetime
import json
import subprocess
import threading
import time
from pathlib import Path

from eval_runner import claude, codex_app, outcome
from eval_runner.core import aggregate, discover, manifest, summarize_run, unavailable
from eval_runner.process import resume, stop_all, version
from eval_runner.judge import PROFILE, profile
from eval_runner.pins import CODEX_JUDGE_MODEL, SELF_JUDGE_TRANSPORT
from eval_runner.pins import BACKEND_VERSIONS


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('selection', nargs='?', default='skills', help='existing case, eval directory, or skills directory')
    parser.add_argument('--backend', choices=['claude', 'codex'], required=True)
    parser.add_argument('--output', type=Path, required=True, help='new artifact directory outside repository')
    parser.add_argument('--catalog', action='store_true', help='inventory only, no claimed scores')
    parser.add_argument('--runs', type=int, default=1)
    parser.add_argument('--outcome-runs', type=int,
                        help='runs of each case with an outcome check (post-check.sh), in each arm; default --runs')
    parser.add_argument('--concurrency', '-j', type=int, default=1,
                        help='cases executed at once, 1 to 8; each keeps its own directory, and the report keeps selection order')
    parser.add_argument('--model', help='execution model; never changes the judge')
    parser.add_argument('--judge-model', help='pinned judge: haiku for native (default), opus for evidence-v1/v2, codex for --judge-transport codex')
    parser.add_argument('--judge-transport', choices=['api', 'claude-cli', 'codex'], default='api',
                        help='Independent LLM grading: API key, local Claude subscription CLI, or, for a Codex '
                             'native run, Codex itself on its pinned judge model; context differences are recorded')
    parser.add_argument('--judge-profile', choices=['native', 'evidence-v1', 'evidence-v2'], default='native',
                        help='native scoring; evidence-v1 for Codex; evidence-v2 adds collector evidence for both vendors')
    parser.add_argument('--ablation', choices=['none', 'with-without'], default='none',
                        help='with-without also runs each case with an outcome check and a baseline prompt with no skill loaded, as a baseline')
    parser.add_argument('--regrade-agent-trace', type=Path,
                        help='Transform and regrade a saved Codex report in a new output directory; no execution model is run')
    parser.add_argument('--regrade-delivery', type=Path,
                        help='Recover validated delivery evidence from a retained report; preserve other judgments and scoring profile')
    args = parser.parse_args(argv)
    if args.judge_transport == 'codex' and (args.backend != 'codex' or args.judge_profile != 'native'):
        parser.error('--judge-transport codex judges a Codex run with --judge-profile native only')
    if args.judge_transport == 'codex' and args.regrade_agent_trace:
        parser.error('--judge-transport codex does not regrade a saved report')
    if args.judge_transport == 'codex':
        args.judge_model = args.judge_model or 'codex'
        judge_aliases = ('codex', CODEX_JUDGE_MODEL)
    else:
        args.judge_model = args.judge_model or ('haiku' if args.judge_profile == 'native' else 'opus')
        judge_aliases = ('haiku', PROFILE['model']) if args.judge_profile == 'native' else ('opus', profile(scoring=args.judge_profile)['model'])
    if args.backend == 'claude' and args.judge_transport != 'api' and args.judge_profile != 'evidence-v2':
        parser.error('--judge-transport selects Codex grading only; Claude uses its native evaluator')
    if args.backend == 'claude' and args.judge_profile == 'evidence-v1':
        parser.error('--judge-profile evidence-v1 is not native Claude scoring; select Codex')
    if args.ablation != 'none' and args.judge_profile != 'native':
        parser.error('--ablation with-without runs with --judge-profile native only')
    repo = Path(__file__).resolve().parent
    output = args.output.resolve()
    if output == repo or repo in output.parents or output.exists():
        parser.error('--output must be a new directory outside repository')
    if not 1 <= args.runs <= 50:
        parser.error('--runs must be between 1 and 50')
    if args.outcome_runs is not None and not 1 <= args.outcome_runs <= 50:
        parser.error('--outcome-runs must be between 1 and 50')
    if not 1 <= args.concurrency <= 8:
        parser.error('--concurrency must be between 1 and 8')
    if args.regrade_delivery:
        if (args.regrade_agent_trace or args.catalog or args.ablation != 'none' or args.selection != 'skills'
                or args.model or args.runs != 1 or args.concurrency != 1 or args.judge_model not in judge_aliases):
            parser.error('--regrade-delivery uses captured settings; execution overrides are not allowed')
        from eval_runner.delivery_regrade import run
        return run(args.regrade_delivery, repo, output, args.judge_transport, args.judge_profile)
    if args.regrade_agent_trace:
        if (args.backend != 'codex' or args.catalog or args.ablation != 'none'
                or args.selection != 'skills' or args.model or args.runs != 1 or args.concurrency != 1
                or args.outcome_runs is not None
                or args.judge_model not in judge_aliases):
            parser.error('--regrade-agent-trace uses the captured Codex selection/settings; execution overrides are not allowed')
        from eval_runner.regrade import run
        return run(args.regrade_agent_trace, repo, output, args.judge_transport, args.judge_profile)
    cases = discover(repo, args.selection)
    if not cases:
        parser.error('selection contains no scoped case.yaml files')
    output.mkdir(parents=True)
    before = {str(p.relative_to(repo)): manifest(p) for p in repo.glob('skills/*/tests/evals')}
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip()
    baseline = args.ablation == 'with-without'
    outcome_runs = args.outcome_runs or args.runs

    def runs_of(case):
        """A case's runs in each arm: --outcome-runs for one with an outcome check."""
        return outcome_runs if case['post_check'] else args.runs

    def has_baseline(case):
        """Whether the case runs a baseline arm: under with-without, with an
        outcome check to judge it by and a baseline prompt to send it."""
        return baseline and bool(case['post_check'] and case['baseline_prompt'])
    started = time.monotonic()
    report = {'schema_version': 1, 'backend': args.backend, 'backend_version': version(args.backend),
              'revision': revision, 'repetitions': args.runs, 'outcome_repetitions': outcome_runs,
              'selection': args.selection,
              'codex_runtime': 'app-server' if args.backend == 'codex' else None,
              'mode': 'catalog' if args.catalog else 'run', 'ablation': args.ablation,
              'model': args.model,
              'started_at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
              'cases': []}
    (output / 'source-before.json').write_text(json.dumps(before, indent=2) + '\n')

    def summarize():
        report['summary'] = aggregate(report['cases'])
        if baseline:
            report['summary_without'] = aggregate([{'runs': c['runs_without']} for c in report['cases'] if 'runs_without' in c])
        report['outcome'] = {'with': outcome.summarize(report['cases'], 'runs'),
                             **({'without': outcome.summarize(report['cases'], 'runs_without')} if baseline else {})}
        report['duration_seconds'] = round(time.monotonic() - started, 3)
    judge_config = {**(profile(args.judge_transport, args.judge_profile) if args.judge_model in judge_aliases else {'model': None}),
                    'requested_model': args.judge_model, 'observation': 'not observed',
                    'engine': 'claude plugin eval' if args.backend == 'claude' else profile(args.judge_transport)['engine']}
    # Who judged the llm graders: the profile, how the judge was reached, and its model.
    report['judge'] = {'profile': args.judge_profile,
                       'transport': (SELF_JUDGE_TRANSPORT['claude'] if args.backend == 'claude' and args.judge_profile == 'native'
                                     else args.judge_transport),
                       'model': judge_config['model']}

    def pending(case):
        return [summarize_run([unavailable(g, 'not_run', 'Execution pending') for g in case['graders']]) |
                {'requested_execution_model': args.model, 'execution_model': None, 'judge': dict(judge_config),
                 'outcome': outcome.unable('Execution pending') if case['post_check'] else None}
                for _ in range(runs_of(case))]
    for case in cases:
        report['cases'].append({'id': case['id'], 'identity': case['identity'], 'skills': case['skills'],
                                'backend': args.backend, 'backend_version': report['backend_version'],
                                'revision': revision, 'repetitions': runs_of(case), 'settings': case['settings'],
                                'outcome_check': bool(case['post_check']),
                                'requested_execution_model': args.model, 'execution_model': [None] * runs_of(case),
                                'judge': dict(judge_config), 'runs': pending(case),
                                **({'runs_without': pending(case)} if has_baseline(case) else {})})
    summarize()
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    def unable_runs(case, category, reason):
        return [summarize_run([unavailable(g, category, reason) for g in case['graders']]) |
                {'outcome': outcome.unable(reason) if case['post_check'] else None} for _ in range(runs_of(case))]

    def interrupted_runs(case):
        return unable_runs(case, 'execution', 'Interrupted by operator')

    halted = threading.Event()

    def run_case(number, case):
        """One case's runs; returns its record and whether the operator interrupted it,
        or None for a case not started because an interruption came first."""
        if halted.is_set():
            return None
        record = dict(report['cases'][number])
        interrupted = False
        if args.catalog:
            reasons = []
            if args.backend == 'codex':
                try:
                    codex_app.selected_skills(case)
                    reasons = codex_app.unsupported_graders(case)
                except (OSError, ValueError) as exc:
                    reasons = [str(exc)]
            record['runs'] = unable_runs(case, 'not_run', '; '.join(reasons) or 'Catalog only; execution not requested')
            if has_baseline(case):
                record['runs_without'] = unable_runs(case, 'not_run', 'Catalog only; execution not requested')
        else:
            dest = output / f'case-{number:03d}'
            dest.mkdir()
            try:
                expected_version = BACKEND_VERSIONS[args.backend]
                if report['backend_version'] != expected_version:
                    raise ValueError(f"Unsupported backend version {report['backend_version']}; measured adapter requires {expected_version}")
                if args.judge_model not in judge_aliases:
                    raise ValueError('Unsupported judge model: no measured profile; execution model must not change the judge')
                adapter_args = (case, repo, dest, runs_of(case), args.model, args.judge_model)
                options = {'scoring': args.judge_profile} if args.judge_profile != 'native' else {}
                if baseline:
                    options['ablation'] = args.ablation
                if args.backend == 'codex':
                    record.update(codex_app.execute(*adapter_args, judge_transport=args.judge_transport, **options))
                    if has_baseline(case):
                        # The baseline: the same case, no skill installed.
                        without = codex_app.execute(case, repo, dest / 'without', *adapter_args[3:],
                                                    judge_transport=args.judge_transport, arm='without', **options)
                        record['runs_without'] = without['runs']
                        record['execution_model_without'] = without.get('execution_model')
                else:
                    claude_options = {**options, 'judge_transport': args.judge_transport} if args.judge_profile != 'native' else options
                    record.update(claude.execute(*adapter_args, **claude_options))
                if has_baseline(case) and len(record.get('runs_without') or []) != runs_of(case):
                    raise ValueError('The adapter returned no baseline arm')
                if not has_baseline(case) and 'runs_without' in record:
                    raise ValueError('The adapter ran a baseline arm the case has no outcome check for')
            except KeyboardInterrupt:
                halted.set()
                interrupted = True
                record['runs'] = interrupted_runs(case)
                if has_baseline(case):
                    record['runs_without'] = interrupted_runs(case)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                record['runs'] = unable_runs(case, 'execution', str(exc))
                if has_baseline(case):
                    record['runs_without'] = unable_runs(case, 'execution', str(exc))
        return record, interrupted

    write_lock = threading.Lock()

    def record_case(number, record):
        for result in record['runs'] + record.get('runs_without', []):
            result.setdefault('requested_execution_model', args.model)
            result.setdefault('execution_model', None)
            result.setdefault('judge', record['judge'])
            result.setdefault('duration_seconds', None)
            result.setdefault('usage', None)
            result.setdefault('outcome', outcome.unable('The adapter checked no outcome') if record['outcome_check'] else None)
        with write_lock:
            report['cases'][number] = record
            summarize()
            (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
        print(f"{record['id']}: {', '.join(r['status'] for r in record['runs'])}"
              + (f"; without the skill: {', '.join(r['status'] for r in record['runs_without'])}" if 'runs_without' in record else '')
              + (f"; outcome {', '.join(r['outcome']['status'] for r in record['runs'])}"
                 + (f" with, {', '.join(r['outcome']['status'] for r in record['runs_without'])} without" if 'runs_without' in record else '')
                 if record['outcome_check'] else ''), flush=True)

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
                    result = (dict(report['cases'][number], runs=interrupted_runs(case),
                                   **({'runs_without': interrupted_runs(case)} if has_baseline(case) else {})), True)
                record_case(number, result[0])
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
                    record = dict(report['cases'][number])
                    record['runs'] = interrupted_runs(cases[number])
                    if has_baseline(cases[number]):
                        record['runs_without'] = interrupted_runs(cases[number])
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
    summarize()
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report['summary']))
    if baseline:
        print('Without the skill: ' + json.dumps(report['summary_without']))
    if report['outcome']['with']['cases']:
        print('Outcome: ' + json.dumps({arm: {k: v for k, v in o.items() if k != 'definition'} for arm, o in report['outcome'].items()}))
    print(f"Report: {output / 'report.json'}")
    summaries = [report['summary']] + ([report['summary_without']] if baseline else [])
    if before != after or any(s['unable'] for s in summaries):
        return 2
    # The baseline's graders ask whether a skill it never had was followed: only
    # its outcome counts, so its failed graders don't fail the run.
    return int(report['summary']['failed'] > 0)


if __name__ == '__main__':
    raise SystemExit(main())
