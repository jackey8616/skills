"""The follow rate's Claude Code runs: the native `claude plugin eval`, its
scores kept beside their normalization."""
import json
import os
import secrets
import shutil
from pathlib import Path

from . import outcome
from .core import summarize_run, unavailable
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


def normalize(case, native, requested):
    """The native result's runs, each judgment checked against the case's own
    grader and the score against the native one."""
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


def native_call(case, cwd, target, eval_dir, output, repetitions, model, environment=None):
    """One `claude plugin eval` call of the case: (its result, the case's, its process, the result's path)."""
    result_path = output / 'native.json'
    argv = ['claude', 'plugin', 'eval', str(target),
            '--eval-dir', eval_dir, '--case', case['path'].name,
            '--runs', str(repetitions), '--ablation', 'none',  # claude plugin eval's own flag: the skill's arm only
            '--judge-model', PROFILE['model'],
            '--scaffold', '--trust-plugin', '--no-publish', '--keep-temp',
            '--output-dir', str(output / 'native'), '--json', str(result_path),
            '--allow-tools', 'Bash', 'Write', 'Edit', 'Agent']
    if model:
        argv += ['--model', model]
    process = run(argv, cwd, output / 'process',
                  repetitions * (case['settings'].get('timeout_seconds', 600) + 600),
                  **({'env': environment} if environment else {}))
    native = json.loads(result_path.read_text()) if result_path.is_file() else {}
    return native, next((c for c in native.get('cases', []) if c['name'] == case['path'].name), {}), process, result_path


def isolated(case, skills):
    """shutil.copytree's ignore for the copy of skills/ a run of the case
    loads. It leaves out every outcome check, every other case, and the files
    directly in a tests/, such as a skill's per-case test scripts, which hold
    the replies and fixes they expect. Another case's fixture can hold this
    case's answer, as one case's starting code is often another's reference
    solution. It keeps the case's own folder and the way to it, and the other
    folders of its skill's tests/, such as a fixture/ its place-files.sh
    sources."""
    skills = Path(skills).resolve()
    own = case['path'].resolve()

    def ignore(directory, names):
        here = Path(directory).resolve()
        left = set(outcome.hidden(directory, names))
        for name in names:
            path = here / name
            parts = path.relative_to(skills).parts
            if len(parts) < 2 or parts[1] != 'tests' or path == own or path in own.parents or own in path.parents:
                continue
            shared = len(parts) > 2 and parts[2] != 'evals' and (len(parts) > 3 or path.is_dir()) \
                and parts[0] == own.relative_to(skills).parts[0]
            if not shared:
                left.add(name)
        return left
    return ignore


def execute(case, repo, output, repetitions, model):
    """The case's runs with its skills and hooks loaded, graded by its graders
    and `claude plugin eval`'s own judge. No outcome check runs here: every
    post-check* file, every other case and every per-case test script is
    left out of the copy of skills/ it loads."""
    # A disposable layout lets native relative plugins/scaffolds resolve. It
    # is a run artifact, never a second maintained suite, and leaves out
    # every outcome check, every other case and every per-case test script:
    # the agent can read the skills it loads.
    snapshot = output / 'source'
    shutil.copytree(repo / 'skills', snapshot / 'skills', ignore=isolated(case, repo / 'skills'))
    from .delivery import applies
    has_delivery = any(applies(g) for g in case['graders'])
    if has_delivery:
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
    native, match, process, result_path = native_call(case, snapshot, target, eval_dir, output, repetitions, model, environment)
    runs = normalize(case, match, repetitions)
    # Native temporary trace paths can be cleaned by the CLI. Preserve readable copies now.
    actual_models = keep_traces(case, output, runs, 'trace')
    if has_delivery:
        from .native_delivery import score_delivery
        runs = score_delivery(case, output, runs)
    return {'runs': runs, 'native_result': str(result_path), 'process': process,
            'execution_model': actual_models,
            'judge': {**PROFILE, 'requested_model': 'haiku', 'engine': 'claude plugin eval',
                      'version': native.get('claudeVersion')}}
