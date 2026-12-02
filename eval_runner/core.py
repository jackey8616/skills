"""Source loading, evidence identities, and coverage accounting."""
import hashlib
import json
import re
from pathlib import Path

import yaml


def digest(data):
    return hashlib.sha256(data).hexdigest()


def front(path):
    text = path.read_text()
    match = re.match(r'\A---\n(.*?)\n---\n(.*)', text, re.S)
    return (yaml.safe_load(match[1]) or {}, match[2].strip()) if match else ({}, text.strip())


def manifest(root):
    return {str(p.relative_to(root)): {'sha256': digest(p.read_bytes()),
                                      'mode': p.lstat().st_mode & 0o777,
                                      'link': str(p.readlink()) if p.is_symlink() else None}
            for p in sorted(root.rglob('*')) if p.is_file()}


def identity(files):
    return digest(json.dumps(files, sort_keys=True).encode())


def load_case(path, repo):
    path = path.resolve()
    meta = yaml.safe_load((path / 'case.yaml').read_text())
    settings, prompt = front(path / 'prompt.md')
    skill = path.parents[2]
    plugins = [(path / p).resolve() for p in meta.get('plugins', [])] or [skill]
    graders = []
    for p in sorted((path / 'graders').glob('*.md')):
        config, body = front(p)
        graders.append({'name': p.stem, 'path': str(p.relative_to(repo)),
                        'sha256': digest(p.read_bytes()), 'config': config,
                        'text': body})
    return {'id': f'{skill.name}/{path.name}', 'path': path, 'skill': skill,
            'plugins': plugins, 'meta': meta, 'settings': settings,
            'prompt': prompt, 'graders': graders, 'identity': identity(manifest(path)),
            'skills': {p.name: identity({k: v for k, v in manifest(p).items()
                                        if not k.startswith('tests/')}) for p in plugins}}


def discover(repo, selection):
    selected = (repo / selection).resolve()
    cases = sorted(repo.glob('skills/*/tests/evals/*/case.yaml'))
    return [load_case(p.parent, repo) for p in cases
            if selected == p.parent or selected in p.parents]


def unavailable(g, category, reason):
    return {**g, 'status': 'unable', 'category': category, 'reason': reason,
            'passed': None}


def summarize_run(judgments, reason=None):
    total = sum(g['config'].get('weight', 1) for g in judgments)
    evaluated = [g for g in judgments if g['status'] == 'evaluated']
    earned = sum(g['config'].get('weight', 1) for g in evaluated if g['passed'])
    complete = len(evaluated) == len(judgments) and bool(judgments) and not reason
    return {'status': ('passed' if earned == total else 'failed') if complete else 'unable',
            'score': earned / total if complete and total else None,
            'partial': {'evaluated_judgments': len(evaluated), 'total_judgments': len(judgments),
                        'earned_weight': earned, 'total_weight': total},
            'reason': reason, 'judgments': judgments}


def aggregate(cases):
    complete = [c for c in cases if c['runs'] and all(r['status'] != 'unable' for r in c['runs'])]
    scores = [sum(r['score'] for r in c['runs']) / len(c['runs']) for c in complete]
    passed = sum(all(r['status'] == 'passed' for r in c['runs']) for c in complete)
    return {'coverage': {'numerator': len(complete), 'denominator': len(cases),
                         'definition': 'Cases with every required judgment evaluated in every requested repetition / all selected cases'},
            'passed': passed, 'failed': len(complete) - passed,
            'unable': len(cases) - len(complete),
            'score': sum(scores) / len(scores) if scores else None,
            'score_definition': 'Mean of per-case mean weighted scores, fully evaluated cases only'}
