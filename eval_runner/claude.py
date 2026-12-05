"""Run the native Claude evaluator and preserve its scores alongside normalization."""
import json
import shutil
from pathlib import Path

from .core import summarize_run, unavailable
from .process import run
from .judge import PROFILE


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


def normalize(case, native, requested):
    output = []
    originals = native.get('arms', {}).get('with', [])
    for i in range(requested):
        source = originals[i] if i < len(originals) else {}
        by_name = {g['name']: g for g in source.get('graders', [])}
        judgments = []
        for g in case['graders']:
            observed = by_name.get(g['name'])
            if not observed:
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
        result = summarize_run(judgments, source.get('error') or (None if source else 'Repetition not executed'))
        result['native'] = source
        if result['score'] is not None and result['score'] != source.get('score'):
            result = summarize_run([unavailable(g, 'grading', 'Native score normalization mismatch')
                                    for g in case['graders']]) | {'native': source}
        output.append(result)
    return output


def execute(case, repo, output, repetitions, model, judge, scoring='native', judge_transport='api'):
    # A disposable, byte-identical layout lets native relative plugins/scaffolds resolve.
    # It is a run artifact, never a second maintained suite.
    snapshot = output / 'source'
    shutil.copytree(repo / 'skills', snapshot / 'skills')
    if scoring == 'evidence-v2':
        from .native_evidence import instrument
        instrument(case, repo, snapshot, output)
    has_dependencies = bool(case['meta'].get('plugins'))
    target = snapshot / 'skills' if has_dependencies else snapshot / 'skills' / case['skill'].name
    eval_dir = f"{case['skill'].name}/tests/evals" if has_dependencies else 'tests/evals'
    result_path = output / 'native.json'
    argv = ['claude', 'plugin', 'eval', str(target),
            '--eval-dir', eval_dir, '--case', case['path'].name,
            '--runs', str(repetitions), '--ablation', 'none', '--judge-model', PROFILE['model'] if judge == 'haiku' or scoring == 'evidence-v2' else judge,
            '--scaffold', '--trust-plugin', '--no-publish', '--keep-temp',
            '--output-dir', str(output / 'native'), '--json', str(result_path),
            '--allow-tools', 'Bash', 'Write', 'Edit', 'Agent']
    if model:
        argv += ['--model', model]
    process = run(argv, snapshot, output / 'process',
                  repetitions * (case['settings'].get('timeout_seconds', 600) + 600))
    native = json.loads(result_path.read_text()) if result_path.is_file() else {}
    match = next((c for c in native.get('cases', []) if c['name'] == case['path'].name), {})
    runs = normalize(case, match, repetitions)
    # Native temporary trace paths can be cleaned by the CLI. Preserve readable copies now.
    actual_models = [None] * repetitions
    for i, result in enumerate(runs):
        trace = result.get('native', {}).get('tracePath')
        if trace and Path(trace).is_file():
            dest = output / f'trace-{i + 1}.jsonl'
            shutil.copyfile(trace, dest)
            result['trace_copy'] = str(dest)
            init = [json.loads(line) for line in dest.read_text().splitlines() if line.strip()]
            actual_model = next((e.get('model') for e in init if e.get('type') == 'system' and e.get('subtype') == 'init'), None)
            actual_models[i] = actual_model
            result['execution_model'] = actual_model
            if actual_model is None:
                result.update(summarize_run([unavailable(g, 'missing_evidence', 'Native execution model identity is missing') for g in case['graders']]))
        elif result['status'] != 'unable':
            result.update(summarize_run([unavailable(g, 'missing_evidence', 'Native trace unavailable')
                                         for g in case['graders']]))
    native_summary = None
    if scoring == 'evidence-v2':
        from .native_evidence import score
        from .judge import profile
        native_summary = runs
        runs = score(case, output, runs, judge_transport)
    return {'runs': runs, 'native_result': str(result_path), 'process': process,
            'execution_model': actual_models,
            **({'native_runs': native_summary} if native_summary is not None else {}),
            'judge': (profile(judge_transport, scoring) if scoring == 'evidence-v2' else
                      {**PROFILE, 'requested_model': judge, 'engine': 'claude plugin eval',
                       'version': native.get('claudeVersion'), 'ablation': 'none'})}
