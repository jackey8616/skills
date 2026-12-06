"""Reassess delivery evidence only; preserve other judgments and scoring identity.

Both vendors' saved reports are supported. All inputs come from retained text,
never from a retained project. The original report is read, hashed, and left alone.
"""
import copy
import json
from pathlib import Path

from . import delivery, judge
from .core import aggregate, digest, discover, summarize_arm
from .evidence import grade

FIELDS = ('name', 'path', 'sha256', 'config', 'text')


def retained(previous, evidence, project):
    if evidence.get('delivery'):
        return evidence['delivery']
    documents, sources, diagnostics = {}, [], []
    for g in previous.get('judgments', []):
        supplied = g.get('evidence') or {}
        text = supplied.get('text', (supplied.get('native') or {}).get('evidence'))
        target = g['config'].get('target', g['config'].get('focus'))
        if delivery.applies(g):
            if isinstance(text, str):
                sources.append({'source': delivery.RECORD, 'text': text, 'sha256': delivery.sha(text)})
            elif g.get('reason'):
                diagnostics.append({'source': delivery.RECORD, 'reason': 'original: ' + g['reason']})
        elif isinstance(target, dict) and isinstance(text, str):
            # The original adapter/native runner supplied this text to a file
            # grader. A merely present project file supplies no historical proof.
            path = Path(target['path'])
            if path.is_absolute() or '..' in path.parts or g.get('status') != 'evaluated':
                continue
            documents[str(project / path)] = {'text': text, 'sha256': delivery.sha(text)}
    return {'documents': documents, 'sources': sources, 'diagnostics': diagnostics}


def run(source, repo, output, transport, scoring='native'):
    source = source.resolve()
    root = source.parent
    output = output.resolve()
    if output == root or root in output.parents or output.exists():
        raise ValueError('Use a new output directory outside the original capture')
    source_bytes = source.read_bytes()
    report = json.loads(source_bytes)
    cases = {c['id']: c for c in discover(repo, 'skills')}
    compatibility = json.loads(Path(__file__).with_name('delivery_compat.json').read_text())
    tracked = {str(source): digest(source_bytes)}

    def read(name):
        path = Path(name)
        if not path.is_absolute():
            path = root / path
        text = delivery.safe_text(root, path)
        tracked[str(path)] = digest(text.encode('utf-8'))
        return text

    if not report.get('sources_unchanged') or not report.get('cases'):
        raise ValueError('Expected a finished evaluation report with unchanged case sources')
    for old in report['cases']:
        case = cases[old['id']]
        if not any(delivery.applies(g) for g in case['graders']):
            continue
        # Exact current identity or the published pre-fix case; no arbitrary
        # changed prompt, grader, or skill is silently accepted as compatible.
        identities = [{k: case[k] for k in ('identity', 'skills', 'settings')},
                      {k: compatibility[k] for k in ('identity', 'skills', 'settings')}]
        if {k: old[k] for k in ('identity', 'skills', 'settings')} not in identities:
            raise ValueError('Unknown delivery case identity')
        profile = old['judge']
        if profile.get('protocol', 'native') != scoring:
            raise ValueError('Delivery-only recovery preserves the original scoring profile')
        expected = judge.profile(transport, scoring)
        if old['backend'] == 'codex':
            if profile != {**expected, 'requested_model': profile.get('requested_model')}:
                raise ValueError('Original judge profile differs')
        elif old['backend'] == 'claude':
            if scoring == 'native':
                if any(profile.get(k) != v for k, v in judge.PROFILE.items()):
                    raise ValueError('Original native Claude judge profile differs')
            elif profile != expected:
                raise ValueError('Original Claude evidence profile differs')
        else:
            raise ValueError('Unsupported source backend')
        accepted = {g['sha256']: g for g in case['graders'] + compatibility['graders']}
        for key in ('runs', 'runs_without'):
            for previous in old.get(key, []):
                for g in previous['judgments']:
                    if g['sha256'] not in accepted or any(g[k] != accepted[g['sha256']][k] for k in FIELDS):
                        raise ValueError('Unknown original grader definition')
    output.mkdir(parents=True)
    result = copy.deepcopy(report)
    result.update(mode='delivery-evidence-regrade', source_report=str(source),
                  source_report_sha256=digest(source_bytes), recovery_policy=delivery.POLICY)
    for old, case_out in zip(report['cases'], result['cases']):
        case = cases[old['id']]
        selected = next((g for g in case['graders'] if delivery.applies(g)), None)
        if selected is None:
            continue
        case_out['grading_definition_identity'] = case['identity']
        case_out['source_identity'] = old['identity']
        for key in ('runs', 'runs_without'):
            for number, previous in enumerate(old.get(key, []), 1):
                evidence = {'complete': False, 'trace': [], 'last_message': None}
                project = Path('/unavailable-original-project')
                try:
                    path = previous.get('delivery_evidence_path') or previous.get('evidence_path')
                    if path:
                        evidence = json.loads(read(path))
                        project = Path(path).parent / 'project'
                    if old['backend'] == 'claude':
                        events = [json.loads(line) for line in read(previous['trace_copy']).splitlines() if line.strip()]
                        init = next(e for e in events if e.get('type') == 'system' and e.get('subtype') == 'init')
                        project = Path(init['cwd'])
                        ends = [e for e in events if e.get('type') == 'result' and not e.get('parent_tool_use_id')]
                        evidence.update(trace=events, last_message=ends[-1].get('result') if ends else None,
                            complete=bool(ends and ends[-1].get('subtype') == 'success' and ends[-1].get('is_error') is False
                                and ends[-1].get('stop_reason') == 'end_turn'))
                    kept = retained(previous, evidence, project)
                    evidence['delivery'] = delivery.capture(evidence, project, retained=kept)
                except (OSError, ValueError, KeyError, StopIteration) as exc:
                    evidence['delivery'] = {'policy': delivery.POLICY, 'state': 'unable',
                        'reason': 'historical_collection: ' + str(exc), 'diagnostics': []}
                folder = output / old['id'].replace('/', '-') / key / str(number)
                folder.mkdir(parents=True)
                judges = {'claude-cli': judge.CLIJudge, 'codex': judge.CodexJudge}
                options = {'scoring': scoring, 'task_prompt': case['prompt']}
                if transport in judges:
                    options['llm_transport'] = judges[transport](folder / 'judge', scoring)
                new = grade(selected, evidence, project, **options)
                original = next(g for g in previous['judgments'] if delivery.applies(g))
                new['recovery'] = {'source_report': str(source), 'source_report_sha256': digest(source_bytes),
                    'original_grader': {k: original[k] for k in FIELDS}, 'original_status': original['status'],
                    'applied_grader_sha256': selected['sha256'], 'policy': delivery.POLICY}
                judgments = [new if delivery.applies(g) else copy.deepcopy(g) for g in previous['judgments']]
                judgments.extend(previous.get('indicators', []))
                dest = folder / 'evidence.json'
                dest.write_text(json.dumps(evidence, indent=2) + '\n')
                case_out[key][number - 1] = {**previous, **summarize_arm(judgments, previous.get('reason')),
                    'delivery_evidence_path': str(dest), 'original_run': previous}
    for name, sha in tracked.items():
        if digest(delivery.safe_text(root, name).encode('utf-8')) != sha:
            raise ValueError('Source capture changed during recovery')
    result['capture_files_unchanged'] = True
    result['source_files'] = tracked
    result['summary'] = aggregate(result['cases'])
    if any('runs_without' in c for c in result['cases']):
        result['summary_without'] = aggregate([{**c, 'runs': c.get('runs_without', [])} for c in result['cases']])
    (output / 'report.json').write_text(json.dumps(result, indent=2) + '\n')
    summaries = [result['summary']] + ([result['summary_without']] if 'summary_without' in result else [])
    return 2 if any(s['unable'] for s in summaries) else int(any(s['failed'] for s in summaries))
