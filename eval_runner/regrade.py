"""Regrade saved Codex app-server captures in a new directory, without rerunning execution."""
import copy
import json
from pathlib import Path

from . import outcome
from .app_trace import transform
from .core import aggregate, digest, discover, manifest, summarize_arm, unavailable, indicator, with_only
from .evidence import grade
from .judge import CLIJudge, CodexJudge, call, profile, grade as grade_text
from .plugin_hooks import selected_hooks, verify_copies


def unexecuted(previous):
    """An app-server run that produced no evidence: its scaffold failed, or its
    execution ended in an error such as the case's deadline before any trace."""
    return (previous.get('runtime') == 'app-server' and not previous.get('evidence_path')
            and bool(previous.get('judgments'))
            and all(j.get('status') == 'unable' and j.get('category') == 'execution' for j in previous['judgments']))


def run(source, repo, output, transport, scoring='native'):
    profile(transport, scoring)
    source = source.resolve()
    source_root = source.parent
    if output == source_root or source_root in output.parents:
        raise ValueError('Regraded artifacts must be outside the original capture directory')
    source_bytes = source.read_bytes()
    captured = json.loads(source_bytes)
    before = {str(p.relative_to(repo)): manifest(p) for p in repo.glob('skills/*/tests/evals')}
    originals = {c['id']: c for c in discover(repo, 'skills')}
    if not captured.get('cases') or not captured.get('sources_unchanged'):
        raise ValueError('Source must be a finished report with unchanged case sources')
    ids = [c['id'] for c in captured['cases']]
    if len(ids) != len(set(ids)):
        raise ValueError('Source report has duplicate case IDs')
    baseline = captured.get('ablation', 'none') == 'with-without'

    def arms_of(case):
        # Legacy with-without reports ran every case in both arms. New reports
        # explicitly mark cases without an outcome check as with-only.
        return ('runs', 'runs_without') if baseline and case.get('outcome_check', True) else ('runs',)

    def judgments(previous):
        return previous['judgments'] + previous.get('indicators', [])

    def summarize():
        report['summary'] = aggregate(report['cases'])
        if baseline:
            report['summary_without'] = aggregate([{'runs': c['runs_without']} for c in report['cases'] if 'runs_without' in c])

        if 'outcome' in captured:
            # Keep each captured outcome, but recalculate its coverage from the
            # newly evaluated judgments. Never rerun checks on mutable projects.
            report['outcome'] = {'with': outcome.summarize(report['cases'], 'runs'),
                                 **({'without': outcome.summarize(report['cases'], 'runs_without')} if baseline else {})}

    def pending(previous):
        result = summarize_arm([indicator(g, None) if baseline and with_only(g)
                                else unavailable(g, 'not_run', 'Trace regrading pending')
                                for g in judgments(previous)])
        if 'outcome' in previous:
            result['outcome'] = copy.deepcopy(previous['outcome'])
        return result

    def judge_for(dest, name):
        factory = {'claude-cli': CLIJudge, 'codex': CodexJudge}.get(transport)
        return factory(dest / 'judges' / name, scoring) if factory else call

    # Validate both arms before any judge call or output mutation.
    for old in captured['cases']:
        original = originals[old['id']]
        source_scoring = old['judge'].get('protocol', 'native')
        if source_scoring != 'native' and scoring == 'native':
            raise ValueError('Cannot retain evidence-v1 judgments as native scores')
        expected_profile = {**profile(transport, source_scoring), 'requested_model': old['judge'].get('requested_model')}
        if (old.get('backend') != 'codex' or old.get('backend_version') != 'codex-cli 0.166.0'
                or old['identity'] != original['identity'] or old['skills'] != original['skills']
                or old['settings'] != original['settings'] or old['judge'] != expected_profile):
            raise ValueError('Source version, case/skill identity, settings or judge profile differs: ' + old['id'])
        if 'outcome_check' in old and (type(old['outcome_check']) is not bool
                                      or old['outcome_check'] != bool(original.get('post_check'))):
            raise ValueError('Source outcome-check selection differs: ' + old['id'])
        arms = arms_of(old)
        if 'runs_without' in old and 'runs_without' not in arms:
            raise ValueError('Source has an unexpected baseline arm: ' + old['id'])
        if any(not isinstance(old.get(arm), list) or not old[arm] for arm in arms):
            raise ValueError('Source report is missing an ablation arm: ' + old['id'])
        if not baseline and 'runs_without' in old:
            raise ValueError('Baseline runs require with-without metadata')
        for previous in (r for arm in arms for r in old[arm]):
            if unexecuted(previous):
                continue
            if previous.get('runtime') != 'app-server':
                raise ValueError('Source run is not an app-server capture: ' + old['id'])
            if not previous.get('transport') or not previous.get('evidence_path'):
                raise ValueError('App-server source has no captured transport/evidence: ' + old['id'])
            ordered = sorted(judgments(previous), key=lambda g: g['name'])
            expected = sorted(original['graders'], key=lambda g: g['name'])
            if len(ordered) != len(expected) or any(
                    any(g[k] != required[k] for k in ('name', 'path', 'sha256', 'config', 'text'))
                    for g, required in zip(ordered, expected)):
                raise ValueError('Original grader definitions differ: ' + old['id'])
    output.mkdir(parents=True)
    (output / 'source-before.json').write_text(json.dumps(before, indent=2) + '\n')
    hashes = {str(source): digest(source_bytes)}

    def read(path):
        path = Path(path).resolve()
        if source_root not in path.parents or not path.is_file():
            raise ValueError('Captured evidence is missing or outside its source directory')
        data = path.read_bytes()
        sha = digest(data)
        if str(path) in hashes and hashes[str(path)] != sha:
            raise ValueError('Captured evidence changed during regrading')
        hashes[str(path)] = sha
        return data.decode('utf-8')

    report = {**captured, 'schema_version': 1, 'mode': 'agent-trace-regrade', 'source_report': str(source),
              'source_report_sha256': digest(source_bytes), 'requested_judge_profile': profile(transport, scoring), 'cases': [
                  {**old, **{arm: [pending(previous) for previous in old[arm]] for arm in arms_of(old)}}
                  for old in captured['cases']],
              'adapter_sources': {p.name: digest(p.read_bytes()) for p in sorted(Path(__file__).parent.glob('*.py'))}}
    summarize()
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    for number, old in enumerate(captured['cases']):
        case = copy.deepcopy(old)
        case['source_report'] = str(source)
        case['judge'] = {**profile(transport, scoring), 'requested_model': (old['judge'].get('requested_model') if scoring == 'native' else profile(transport, scoring)['model'])}
        arms = arms_of(old)
        for arm in arms:
            case[arm] = []
            for repetition, previous in enumerate(old[arm], 1):
                if unexecuted(previous):
                    # Nothing ran to regrade: its unable judgments carry over as they were.
                    case[arm].append({**copy.deepcopy(previous), 'judge': case['judge'],
                                         'judgments': [copy.deepcopy(g) | {'retained_from': str(source)}
                                                       for g in previous['judgments']]})
                    continue
                dest = output / f'case-{number:03d}' / arm / f'run-{repetition}'
                dest.mkdir(parents=True)
                project = Path(previous['evidence_path']).parent / 'project'
                folder = Path(previous['transport'])
                root = json.loads(read(folder.parent / 'root.json'))['thread']['id']
                hook_path = folder.parent / 'hooks-plan.json'
                hook_plan = json.loads(read(hook_path)) if hook_path.exists() else None
                verify_copies(hook_plan, [] if arm == 'runs_without' else selected_hooks(originals[old['id']]), read)
                evidence = transform([json.loads(line) for line in read(folder / 'wire.jsonl').splitlines()],
                    root, json.loads(read(folder.parent / 'links.json')), json.loads(read(folder / 'process.json')),
                    project, [json.loads(line) for line in read(folder / 'stdout').splitlines()], hook_plan)
                model_turns = evidence.get('model_calls')
                limit_turns = evidence.get('root_model_calls')
                # Incomplete evidence records no models; its own limitation says why.
                if evidence['complete'] and evidence.get('models', {}).get(root) != previous.get('execution_model'):
                    evidence['complete'] = evidence['calls_complete'] = False
                    evidence['limitations'].append('Captured root model differs from the source report')
                if not limit_turns or limit_turns > old['settings'].get('max_turns', 20):
                    evidence['complete'] = evidence['calls_complete'] = False
                    evidence['limitations'].append('Captured root model-call count is missing or exceeds the original limit')
                if not previous.get('execution_model'):
                    evidence['complete'] = False
                    evidence['limitations'].append('Original execution model identity is incomplete')
                if scoring == 'evidence-v2':
                    saved = json.loads(read(previous['evidence_path']))
                    if 'collector_artifacts' in saved:
                        evidence['collector_artifacts'] = saved['collector_artifacts']
                path = dest / 'evidence.json'
                path.write_text(json.dumps(evidence, indent=2) + '\n')
                updated = []
                for g in judgments(previous):
                    cfg = g['config']
                    target = cfg.get('target', cfg.get('focus', 'last_message'))
                    retry_final = g['status'] == 'unable' and target == 'last_message'
                    if scoring in ('evidence-v1', 'evidence-v2') and cfg['type'] == 'llm' and target != 'trace':
                        # Use the captured file/answer text, never a mutable retained project.
                        text = g.get('evidence', {}).get('text')
                        required = {k: g[k] for k in ('name', 'path', 'sha256', 'config', 'text')}
                        if not isinstance(text, str):
                            updated.append(unavailable(required, 'missing_evidence', 'Original text evidence was not captured'))
                        else:
                            judge_transport = judge_for(dest, g['name'])
                            result = grade_text(g['text'], target, text, judge_transport, scoring, originals[old['id']]['prompt'])
                            base = unavailable(required, 'grading', result['unavailable']) if result.get('unavailable') else {**required, 'status': 'evaluated'}
                            updated.append({**base, **result, 'evidence': {'text': text}})
                    elif cfg['type'] == 'tool_used' or target == 'trace' or retry_final:
                        judge_transport = judge_for(dest, g['name'])
                        required = {k: g[k] for k in ('name', 'path', 'sha256', 'config', 'text')}
                        updated.append(grade(required, evidence, project, judge_transport, scoring, originals[old['id']]['prompt']))
                    else:
                        # File/final-answer judgments retain their original recorded
                        # evidence and outcomes. Never reread mutable project files.
                        updated.append(copy.deepcopy(g) | {'retained_from': str(source)})
                reason = None if evidence['complete'] else '; '.join(evidence['limitations'])
                if baseline:
                    updated = [indicator(g, g.get('passed'), g.get('evidence')) if with_only(g) else g for g in updated]
                result = summarize_arm(updated, reason)
                case[arm].append({**previous, **result, 'evidence_path': str(path), 'model_turns': model_turns,
                                     'judge': case['judge'],
                                     'root_model_turns': limit_turns,
                                     'source_evidence_path': previous['evidence_path'], 'agent_trace_transformed': True})
        report['cases'][number] = case
        summarize()
        (output / 'source-files.json').write_text(json.dumps(hashes, indent=2) + '\n')
        (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
        print(case['id'] + ': ' + '; '.join(arm + ': ' + ', '.join(r['status'] for r in case[arm]) for arm in arms), flush=True)
    unchanged = all(Path(p).is_file() and digest(Path(p).read_bytes()) == sha for p, sha in hashes.items())
    (output / 'source-files.json').write_text(json.dumps(hashes, indent=2) + '\n')
    report['capture_files_unchanged'] = unchanged
    after = {str(p.relative_to(repo)): manifest(p) for p in repo.glob('skills/*/tests/evals')}
    (output / 'source-after.json').write_text(json.dumps(after, indent=2) + '\n')
    report['sources_unchanged'] = before == after
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report['summary']))
    print(f'Report: {output / "report.json"}')
    summaries = [report['summary']] + ([report['summary_without']] if baseline else [])
    return 2 if not unchanged or before != after or any(s['unable'] for s in summaries) else int(any(s['failed'] for s in summaries))
