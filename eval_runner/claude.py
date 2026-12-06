"""Run the native Claude evaluator and preserve its scores alongside normalization."""
import json
import os
import secrets
import shutil
from pathlib import Path

from .core import indicator, summarize_arm, summarize_run, unavailable, with_only
from .process import run
from .judge import PROFILE
from .usage import claude_usage


def unavailable_judgment(grader, observed):
    """Pinned native results encode infrastructure failures in explanations.

    LLM verdicts additionally require actual votes and supplied evidence. A native
    `passed: false` alone is not proof that a judgment was evaluated.
    """
    explanation = observed.get('explanation', '')
    if explanation.startswith(('grader threw:', 'skipped:', 'no mock stand-ins',
                               'failed to read baseline:', 'baseline file ')):
        return explanation
    target = grader['config'].get('target', grader['config'].get('focus'))
    if isinstance(target, dict):
        label = f"file {target['path']}"
        if explanation.startswith((label + ' cannot be shown to the judge as text',
                                   label + ' is an image (',
                                   f"focus {label} could not be prepared as an image",
                                   f"focus {label} was rejected by the API as an image")):
            return explanation
    if grader['config']['type'] == 'llm':
        votes = observed.get('judgeVotes')
        if (not isinstance(votes, list) or len(votes) != PROFILE['votes'] or
                any(type(vote) is not bool for vote in votes) or
                not isinstance(observed.get('evidence'), str)):
            return explanation or 'Native LLM result has no complete votes and evidence'
    if type(observed.get('passed')) is not bool:
        return 'Native judgment has no boolean verdict'
    return None


def normalize(case, native, requested, arm='with', baseline=False):
    """One arm's runs, `with` or, under --ablation with-without, `without`.

    Under with-without the native evaluator counts a with-only grader as a
    sign the plugin fired, not in the score: it is kept as an indicator.
    """
    output = []
    originals = native.get('arms', {}).get(arm, [])
    for i in range(requested):
        source = originals[i] if i < len(originals) else {}
        by_name = {g['name']: g for g in source.get('graders', [])}
        judgments = []
        for g in case['graders']:
            observed = by_name.get(g['name'])
            if baseline and source and not source.get('error') and (
                    (observed and (observed.get('withOnly') or observed.get('scored') is False))
                    or (not observed and with_only(g))):
                item = indicator(g, observed.get('passed') if observed and observed.get('scored') is not False else None,
                                 {'native': observed} if observed else None)
            elif not observed:
                item = unavailable(g, 'missing_evidence', 'Native runner returned no judgment')
            elif source.get('error'):
                item = unavailable(g, 'execution', source['error'])
            elif (reason := unavailable_judgment(g, observed)) is not None:
                item = unavailable(g, 'grading', reason)
            elif observed.get('weight') != g['config'].get('weight', 1):
                item = unavailable(g, 'grading', 'Native weight differs from original grader')
            elif observed.get('withOnly') or observed.get('scored') is False:
                item = unavailable(g, 'grading', 'Native judgment is not part of this scoring arm')
            else:
                item = {**g, 'status': 'evaluated', 'passed': observed['passed'],
                        'evidence': {'trace': source.get('tracePath'), 'native': observed}}
            judgments.append(item)
        result = summarize_arm(judgments, source.get('error') or (None if source else 'Repetition not executed'))
        result['native'] = source
        if result['score'] is not None and result['score'] != source.get('score'):
            result = summarize_run([unavailable(g, 'grading', 'Native score normalization mismatch')
                                    for g in case['graders']]) | {'native': source}
        duration = source.get('durationSeconds')
        result['duration_seconds'] = duration if isinstance(duration, (int, float)) and not isinstance(duration, bool) else None
        output.append(result)
    return output


def keep_traces(case, output, runs, prefix):
    """Copy each run's native trace, which the CLI can clean, and read the
    execution model and token counts from it. Returns the models in run order."""
    models = [None] * len(runs)
    for i, result in enumerate(runs):
        result.setdefault('usage', None)
        trace = result.get('native', {}).get('tracePath')
        if trace and Path(trace).is_file():
            dest = output / f'{prefix}-{i + 1}.jsonl'
            shutil.copyfile(trace, dest)
            result['trace_copy'] = str(dest)
            events = [json.loads(line) for line in dest.read_text().splitlines() if line.strip()]
            actual_model = next((e.get('model') for e in events if e.get('type') == 'system' and e.get('subtype') == 'init'), None)
            models[i] = actual_model
            result['execution_model'] = actual_model
            result['usage'] = claude_usage(events)
            if actual_model is None:
                result.update(summarize_run([unavailable(g, 'missing_evidence', 'Native execution model identity is missing') for g in case['graders']]))
        elif result['status'] != 'unable':
            result.update(summarize_run([unavailable(g, 'missing_evidence', 'Native trace unavailable')
                                         for g in case['graders']]))
    return models


def execute(case, repo, output, repetitions, model, judge, scoring='native', judge_transport='api', ablation='none'):
    baseline = ablation == 'with-without'
    # A disposable, byte-identical layout lets native relative plugins/scaffolds resolve.
    # It is a run artifact, never a second maintained suite.
    snapshot = output / 'source'
    shutil.copytree(repo / 'skills', snapshot / 'skills')
    from .delivery import applies
    has_delivery = any(applies(g) for g in case['graders'])
    if scoring == 'evidence-v2' or has_delivery:
        from .native_evidence import instrument
        instrument(case, repo, snapshot, output)
    has_dependencies = bool(case['meta'].get('plugins'))
    target = snapshot / 'skills' if has_dependencies else snapshot / 'skills' / case['skill'].name
    eval_dir = f"{case['skill'].name}/tests/evals" if has_dependencies else 'tests/evals'
    result_path = output / 'native.json'
    argv = ['claude', 'plugin', 'eval', str(target),
            '--eval-dir', eval_dir, '--case', case['path'].name,
            '--runs', str(repetitions), '--ablation', ablation, '--judge-model', PROFILE['model'] if judge == 'haiku' or scoring == 'evidence-v2' else judge,
            '--scaffold', '--trust-plugin', '--no-publish', '--keep-temp',
            '--output-dir', str(output / 'native'), '--json', str(result_path),
            '--allow-tools', 'Bash', 'Write', 'Edit', 'Agent']
    if model:
        argv += ['--model', model]
    environment = None
    if has_delivery:
        token = secrets.token_hex(32)
        (output / 'delivery-token.json').write_text(json.dumps(token) + '\n')
        environment = {**os.environ, 'DISTILL_LOOP_CAPTURE_TOKEN': token}
    process = run(argv, snapshot, output / 'process',
                  repetitions * (2 if baseline else 1) * (case['settings'].get('timeout_seconds', 600) + 600), **({'env': environment} if environment else {}))
    native = json.loads(result_path.read_text()) if result_path.is_file() else {}
    match = next((c for c in native.get('cases', []) if c['name'] == case['path'].name), {})
    runs = normalize(case, match, repetitions, 'with', baseline)
    # Native temporary trace paths can be cleaned by the CLI. Preserve readable copies now.
    actual_models = keep_traces(case, output, runs, 'trace')
    without = None
    if baseline:
        without = normalize(case, match, repetitions, 'without', True)
        keep_traces(case, output, without, 'trace-without')
    if has_delivery:
        from .native_delivery import score_delivery
        runs = score_delivery(case, output, runs, judge_transport, 'with')
        if without is not None:
            without = score_delivery(case, output, without, judge_transport, 'without')
    native_summary = None
    if scoring == 'evidence-v2':
        from .native_evidence import score
        from .judge import profile
        native_summary = runs
        runs = score(case, output, runs, judge_transport)
    return {'runs': runs, 'native_result': str(result_path), 'process': process,
            'execution_model': actual_models,
            **({'native_runs': native_summary} if native_summary is not None else {}),
            **({'runs_without': without} if baseline else {}),
            'judge': (profile(judge_transport, scoring) if scoring == 'evidence-v2' else
                      {**PROFILE, 'requested_model': judge, 'engine': 'claude plugin eval',
                       'version': native.get('claudeVersion'), 'ablation': ablation})}
