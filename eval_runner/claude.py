"""Run the native Claude evaluator and preserve its scores alongside normalization."""
import json
import os
import secrets
import re
import shutil
from pathlib import Path

import yaml

from . import outcome
from .core import indicator, summarize_arm, summarize_run, unavailable, with_only
from .process import run
from .judge import PROFILE, profile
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
    """One arm's runs of the native result, `with` or, under `claude plugin
    eval --ablation with-without`, `without`. baseline: the runs are part of a
    with-without report.

    In a with-without report a with-only grader counts as a sign the plugin
    fired, not in the score: it is kept as an indicator. evals.py runs each
    arm as its own `--ablation none` call, where the native evaluator scores
    it: the score check then holds over every grader, as the native one does.
    """
    output = []
    originals = native.get('arms', {}).get(arm, [])
    for i in range(requested):
        source = originals[i] if i < len(originals) else {}
        by_name = {g['name']: g for g in source.get('graders', [])}
        judgments, natively_scored = [], []
        for g in case['graders']:
            observed = by_name.get(g['name'])
            if baseline and source and not source.get('error') and (
                    with_only(g) or (observed and (observed.get('withOnly') or observed.get('scored') is False))):
                scored = observed and not observed.get('withOnly') and observed.get('scored') is not False
                item = indicator(g, observed.get('passed') if observed and observed.get('scored') is not False else None,
                                 {'native': observed} if observed else None)
                if scored and type(observed.get('passed')) is bool:
                    natively_scored.append({**g, 'status': 'evaluated', 'passed': observed['passed']})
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
        # What the native evaluator scored: this run's judgments, and any
        # with-only grader it scored in a one-arm call.
        native_view = summarize_run([j for j in judgments if j['status'] != 'indicator'] + natively_scored)
        if result['score'] is not None and native_view['score'] != source.get('score'):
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


def last_message(events):
    """The run's last message: the text of the last result event outside a
    subagent, whatever its subtype or stop reason, or None when the run
    ended with none."""
    ends = [e for e in events if e.get('type') == 'result' and not e.get('parent_tool_use_id')]
    text = ends[-1].get('result') if ends else None
    return text if isinstance(text, str) else None


def outcomes(case, output, runs, prefix):
    """Run the case's post-check.sh on each run's final tree, as the kept
    trace's init event names it, with the run's last message. Without one,
    every run's outcome is None."""
    for i, result in enumerate(runs):
        if not case.get('post_check'):
            result['outcome'] = None
            continue
        try:
            dest = output / f'{prefix}-{i + 1}'
            events = [json.loads(line) for line in Path(result['trace_copy']).read_text().splitlines() if line.strip()]
            init = next(e for e in events if e.get('type') == 'system' and e.get('subtype') == 'init')
            result['outcome'] = outcome.check(outcome.kept_project(init['cwd']), case['post_check'], dest,
                                              last_message(events))
        except (OSError, ValueError, KeyError, TypeError, StopIteration) as exc:
            result['outcome'] = outcome.unable(f'No final tree to check: {exc}')


def baseline_source(case, output):
    """The baseline arm's source: a plugin with no skill, hook or other
    component, holding a copy of the case whose prompt is its baseline
    prompt, under the case's own settings. `claude plugin eval` can't send
    its no-plugin arm another prompt, so evals.py runs this with
    `--ablation none` instead: the agent has no skill of the case's loaded,
    and is asked what the user wanted in plain words."""
    plugin = output / 'source-without' / 'baseline'
    (plugin / '.claude-plugin').mkdir(parents=True)
    (plugin / '.claude-plugin' / 'plugin.json').write_text(json.dumps(
        {'name': 'baseline', 'description': 'No skill: the baseline arm of evals.py --ablation with-without'}) + '\n')
    directory = plugin / 'tests' / 'evals' / case['path'].name
    shutil.copytree(case['path'], directory, ignore=outcome.hidden)
    meta = yaml.safe_load((directory / 'case.yaml').read_text())
    meta.pop('plugins', None)
    (directory / 'case.yaml').write_text(yaml.safe_dump(meta, sort_keys=False))
    text = (directory / 'prompt.md').read_text()
    head = re.match(r'\A---\n.*?\n---\n', text, re.S)
    (directory / 'prompt.md').write_text((head[0] if head else '') + '\n' + case['baseline_prompt'] + '\n')
    return plugin


def native_call(case, cwd, target, eval_dir, output, name, repetitions, model, judge, scoring, environment=None):
    """One `claude plugin eval` call of the case, one arm: (its result, its process)."""
    result_path = output / f'{name}.json'
    argv = ['claude', 'plugin', 'eval', str(target),
            '--eval-dir', eval_dir, '--case', case['path'].name,
            '--runs', str(repetitions), '--ablation', 'none', '--judge-model', PROFILE['model'] if judge == 'haiku' or scoring == 'evidence-v2' else judge,
            '--scaffold', '--trust-plugin', '--no-publish', '--keep-temp',
            '--output-dir', str(output / name), '--json', str(result_path),
            '--allow-tools', 'Bash', 'Write', 'Edit', 'Agent']
    if model:
        argv += ['--model', model]
    process = run(argv, cwd, output / ('process' if name == 'native' else 'process-without'),
                  repetitions * (case['settings'].get('timeout_seconds', 600) + 600),
                  **({'env': environment} if environment else {}))
    native = json.loads(result_path.read_text()) if result_path.is_file() else {}
    return native, next((c for c in native.get('cases', []) if c['name'] == case['path'].name), {}), process, result_path


def execute(case, repo, output, repetitions, model, judge, scoring='native', judge_transport='api', ablation='none'):
    """The case's runs with the skill, and under --ablation with-without, for
    a case with an outcome check and a baseline prompt, its baseline runs.

    Each arm is its own `claude plugin eval --ablation none` call: the with
    arm on the case as it is, the baseline on `baseline_source`. A case with
    no outcome check runs no baseline: its follow-the-skill graders answer
    nothing without the skill."""
    baseline = ablation == 'with-without'
    # A disposable layout lets native relative plugins/scaffolds resolve. It
    # is a run artifact, never a second maintained suite, and leaves out
    # every outcome check: the agent can read the skills it loads.
    snapshot = output / 'source'
    shutil.copytree(repo / 'skills', snapshot / 'skills', ignore=outcome.hidden)
    from .delivery import applies
    has_delivery = any(applies(g) for g in case['graders'])
    if scoring == 'evidence-v2' or has_delivery:
        from .native_evidence import instrument
        instrument(case, repo, snapshot, output)
    has_dependencies = bool(case['meta'].get('plugins'))
    target = snapshot / 'skills' if has_dependencies else snapshot / 'skills' / case['skill'].name
    eval_dir = f"{case['skill'].name}/tests/evals" if has_dependencies else 'tests/evals'
    environment = None
    if has_delivery:
        token = secrets.token_hex(32)
        (output / 'delivery-token.json').write_text(json.dumps(token) + '\n')
        environment = {**os.environ, 'DISTILL_LOOP_CAPTURE_TOKEN': token}
    native, match, process, result_path = native_call(case, snapshot, target, eval_dir, output, 'native', repetitions, model, judge, scoring, environment)
    runs = normalize(case, match, repetitions, 'with', baseline)
    # Native temporary trace paths can be cleaned by the CLI. Preserve readable copies now.
    actual_models = keep_traces(case, output, runs, 'trace')
    outcomes(case, output, runs, 'outcome')
    without = None
    if baseline and case.get('post_check') and case.get('baseline_prompt'):
        plugin = baseline_source(case, output)
        if has_delivery:
            instrument(case, repo, snapshot, output,
                       directory=plugin / 'tests/evals' / case['path'].name,
                       name='instrumentation-without.json')
        _, base_match, _, _ = native_call(case, plugin.parent, plugin, 'tests/evals', output, 'native-without', repetitions, model, judge, scoring, environment)
        without = normalize(case, base_match, repetitions, 'with', True)
        keep_traces(case, output, without, 'trace-without')
        outcomes(case, output, without, 'outcome-without')
    if has_delivery:
        from .native_delivery import score_delivery
        runs = score_delivery(case, output, runs, judge_transport, 'with')
        if without is not None:
            without = score_delivery(case, output, without, judge_transport, 'without')
    native_summary = None
    if scoring == 'evidence-v2':
        from .native_evidence import score
        native_summary = runs
        runs = score(case, output, runs, judge_transport)
        for scored, original in zip(runs, native_summary):
            scored['outcome'] = original.get('outcome')
    return {'runs': runs, 'native_result': str(result_path), 'process': process,
            'execution_model': actual_models,
            **({'native_runs': native_summary} if native_summary is not None else {}),
            **({'runs_without': without} if without is not None else {}),
            'judge': (profile(judge_transport, scoring) if scoring == 'evidence-v2' else
                      {**PROFILE, 'requested_model': judge, 'engine': 'claude plugin eval',
                       'version': native.get('claudeVersion'), 'ablation': ablation})}
