#!/usr/bin/env python3
"""Evaluate unchanged skill behaviour cases with Claude Code or Codex.

Run artifacts must be outside this repository. --catalog selects every case
without spending model calls; run executes supported cases and retains evidence.
"""
import argparse
import concurrent.futures
import json
import subprocess
import threading
from pathlib import Path

from eval_runner import claude, codex
from eval_runner.core import aggregate, discover, manifest, summarize_run, unavailable
from eval_runner.process import resume, stop_all, version
from eval_runner.judge import PROFILE, profile


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('selection', nargs='?', default='skills', help='existing case, eval directory, or skills directory')
    parser.add_argument('--backend', choices=['claude', 'codex'], required=True)
    parser.add_argument('--output', type=Path, required=True, help='new artifact directory outside repository')
    parser.add_argument('--catalog', action='store_true', help='inventory only, no claimed scores')
    parser.add_argument('--runs', type=int, default=1)
    parser.add_argument('--concurrency', '-j', type=int, default=1,
                        help='cases executed at once, 1 to 8; each keeps its own directory, and the report keeps selection order')
    parser.add_argument('--model', help='execution model; never changes the judge')
    parser.add_argument('--judge-model', help='pinned judge: haiku for native (default), opus for evidence-v1/v2')
    parser.add_argument('--judge-transport', choices=['api', 'claude-cli'], default='api',
                        help='Independent LLM grading: API key or local Claude subscription CLI; context differences are recorded')
    parser.add_argument('--judge-profile', choices=['native', 'evidence-v1', 'evidence-v2'], default='native',
                        help='native scoring; evidence-v1 for Codex; evidence-v2 adds collector evidence for both vendors')
    parser.add_argument('--codex-agent-experiment', action='store_true',
                        help='Execute Agent cases with native Codex subagents; preserve raw sessions, but never claim a complete Agent-case score')
    parser.add_argument('--codex-runtime', choices=['exec', 'app-server'], default='exec',
                        help='Codex execution transport; app-server supplies recorded Skill and fresh-thread Agent tools')
    parser.add_argument('--regrade-agent-trace', type=Path,
                        help='Transform and regrade a saved Agent experiment report in a new output directory; no execution model is run')
    args = parser.parse_args(argv)
    args.judge_model = args.judge_model or ('haiku' if args.judge_profile == 'native' else 'opus')
    judge_aliases = ('haiku', PROFILE['model']) if args.judge_profile == 'native' else ('opus', profile(scoring=args.judge_profile)['model'])
    if args.backend == 'claude' and args.judge_transport != 'api' and args.judge_profile != 'evidence-v2':
        parser.error('--judge-transport selects Codex grading only; Claude uses its native evaluator')
    if args.backend == 'claude' and args.judge_profile == 'evidence-v1':
        parser.error('--judge-profile evidence-v1 is not native Claude scoring; select Codex')
    if args.backend == 'codex' and args.judge_profile == 'evidence-v2' and args.codex_runtime != 'app-server' and not args.regrade_agent_trace:
        parser.error('--judge-profile evidence-v2 execution requires --codex-runtime app-server for collector capture')
    if args.backend != 'codex' and args.codex_agent_experiment:
        parser.error('--codex-agent-experiment requires --backend codex')
    if args.codex_runtime != 'exec' and (args.backend != 'codex' or args.codex_agent_experiment or args.regrade_agent_trace):
        parser.error('--codex-runtime app-server requires Codex execution without legacy Agent experiment/regrade flags')
    repo = Path(__file__).resolve().parent
    output = args.output.resolve()
    if output == repo or repo in output.parents or output.exists():
        parser.error('--output must be a new directory outside repository')
    if not 1 <= args.runs <= 50:
        parser.error('--runs must be between 1 and 50')
    if not 1 <= args.concurrency <= 8:
        parser.error('--concurrency must be between 1 and 8')
    if args.regrade_agent_trace:
        if (args.backend != 'codex' or args.catalog or args.codex_agent_experiment
                or args.selection != 'skills' or args.model or args.runs != 1 or args.concurrency != 1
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
    report = {'schema_version': 1, 'backend': args.backend, 'backend_version': version(args.backend),
              'revision': revision, 'repetitions': args.runs, 'selection': args.selection,
              'codex_agent_experiment': args.codex_agent_experiment,
              'codex_runtime': args.codex_runtime if args.backend == 'codex' else None,
              'mode': 'catalog' if args.catalog else 'run', 'cases': []}
    (output / 'source-before.json').write_text(json.dumps(before, indent=2) + '\n')
    judge_config = {**(profile(args.judge_transport, args.judge_profile) if args.judge_model in judge_aliases else {'model': None}),
                    'requested_model': args.judge_model, 'observation': 'not observed',
                    'engine': 'claude plugin eval' if args.backend == 'claude' else profile(args.judge_transport)['engine']}
    for case in cases:
        report['cases'].append({'id': case['id'], 'identity': case['identity'], 'skills': case['skills'],
                                'backend': args.backend, 'backend_version': report['backend_version'],
                                'revision': revision, 'repetitions': args.runs, 'settings': case['settings'],
                                'requested_execution_model': args.model, 'execution_model': [None] * args.runs,
                                'codex_agent_experiment': args.codex_agent_experiment,
                                'judge': dict(judge_config),
                                'runs': [summarize_run([unavailable(g, 'not_run', 'Execution pending') for g in case['graders']]) |
                                         {'requested_execution_model': args.model, 'execution_model': None, 'judge': dict(judge_config)}
                                         for _ in range(args.runs)]})
    report['summary'] = aggregate(report['cases'])
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    def interrupted_runs(case):
        return [summarize_run([unavailable(g, 'execution', 'Interrupted by operator') for g in case['graders']]) for _ in range(args.runs)]

    halted = threading.Event()

    def run_case(number, case):
        """One case's runs; returns its record and whether the operator interrupted it,
        or None for a case not started because an interruption came first."""
        if halted.is_set():
            return None
        record = dict(report['cases'][number])
        interrupted = False
        if args.catalog:
            if args.backend == 'codex' and args.codex_runtime == 'app-server':
                from eval_runner.codex_app import selected_skills, unsupported_graders
                try:
                    selected_skills(case)
                    reasons = unsupported_graders(case)
                except (OSError, ValueError) as exc:
                    reasons = [str(exc)]
            else:
                reasons = codex.limitations(case, args.codex_agent_experiment) if args.backend == 'codex' else []
            if args.codex_agent_experiment and 'Agent' in case['settings'].get('allowed_tools', []):
                reasons.append('Experimental Agent execution has no complete score; child ownership/grouping remain unsupported')
            record['runs'] = [summarize_run([unavailable(g, 'not_run', '; '.join(reasons) or 'Catalog only; execution not requested') for g in case['graders']]) for _ in range(args.runs)]
        else:
            dest = output / f'case-{number:03d}'
            dest.mkdir()
            try:
                expected_version = {'claude': '2.1.314 (Claude Code)', 'codex': 'codex-cli 0.166.0'}[args.backend]
                if report['backend_version'] != expected_version:
                    raise ValueError(f"Unsupported backend version {report['backend_version']}; measured adapter requires {expected_version}")
                if args.judge_model not in judge_aliases:
                    raise ValueError('Unsupported judge model: no measured profile; execution model must not change the judge')
                adapter_args = (case, repo, dest, args.runs, args.model, args.judge_model)
                options = {'scoring': args.judge_profile} if args.judge_profile != 'native' else {}
                if args.backend == 'codex' and args.codex_runtime == 'app-server':
                    from eval_runner import codex_app
                    record.update(codex_app.execute(*adapter_args, judge_transport=args.judge_transport, **options))
                else:
                    record.update(claude.execute(*adapter_args, **({**options, 'judge_transport': args.judge_transport} if options else {})) if args.backend == 'claude' else
                                  codex.execute(*adapter_args, judge_transport=args.judge_transport,
                                                agent_experiment=args.codex_agent_experiment, **options))
            except KeyboardInterrupt:
                halted.set()
                interrupted = True
                record['runs'] = interrupted_runs(case)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                record['runs'] = [summarize_run([unavailable(g, 'execution', str(exc)) for g in case['graders']]) for _ in range(args.runs)]
        return record, interrupted

    write_lock = threading.Lock()

    def record_case(number, record):
        for result in record['runs']:
            result.setdefault('requested_execution_model', args.model)
            result.setdefault('execution_model', None)
            result.setdefault('judge', record['judge'])
        with write_lock:
            report['cases'][number] = record
            report['summary'] = aggregate(report['cases'])
            (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
        print(f"{record['id']}: {', '.join(r['status'] for r in record['runs'])}", flush=True)

    if args.concurrency == 1 or args.catalog:
        for number, case in enumerate(cases):
            record, interrupted = run_case(number, case)
            record_case(number, record)
            if interrupted:
                break
    else:
        # Cases run on worker threads; a terminal's Ctrl-C reaches only this
        # thread, which stops every child and records each case it caught
        # running as interrupted. Cases not yet started stay pending.
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency)
        futures = {pool.submit(run_case, number, case): number for number, case in enumerate(cases)}
        stopped = False
        try:
            for future in concurrent.futures.as_completed(futures):
                if future.result() is None:
                    continue
                record, interrupted = future.result()
                record_case(futures[future], record)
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
            for future in running:
                if not future.cancelled() and future.result() is not None:
                    number = futures[future]
                    record = dict(report['cases'][number])
                    record['runs'] = interrupted_runs(cases[number])
                    record_case(number, record)
        else:
            pool.shutdown(wait=True)
    after = {str(p.relative_to(repo)): manifest(p) for p in repo.glob('skills/*/tests/evals')}
    (output / 'source-after.json').write_text(json.dumps(after, indent=2) + '\n')
    report['sources_unchanged'] = before == after
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report['summary']))
    print(f"Report: {output / 'report.json'}")
    return 2 if before != after or report['summary']['unable'] else int(report['summary']['failed'] > 0)


if __name__ == '__main__':
    raise SystemExit(main())
