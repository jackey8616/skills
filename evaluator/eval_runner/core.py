"""Source loading, evidence identities, and coverage accounting."""
import hashlib
import json
import re
from decimal import Decimal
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


def js_number(value):
    """A float as ECMAScript's Number::toString writes it, from Python's
    shortest round-tripping digits; NaN and the infinities are null."""
    if value != value or value in (float('inf'), float('-inf')):
        return 'null'
    if value == 0:
        return '0'
    sign, raw, exponent = Decimal(repr(value)).as_tuple()
    raw = ''.join(map(str, raw))
    digits = raw.rstrip('0')
    exponent += len(raw) - len(digits)
    k, n = len(digits), len(digits) + exponent
    if k <= n <= 21:
        text = digits + '0' * (n - k)
    elif 0 < n <= 21:
        text = digits[:n] + '.' + digits[n:]
    elif -6 < n <= 0:
        text = '0.' + '0' * -n + digits
    else:
        text = digits[0] + ('.' + digits[1:] if k > 1 else '') + 'e' + ('+' if n > 0 else '-') + str(abs(n - 1))
    return ('-' if sign else '') + text


def input_text(value):
    """A tool input as Claude's evaluator matches input_match against it:
    JSON.stringify, compact, non-ASCII text kept as it is, numbers as
    JavaScript writes them."""
    if isinstance(value, float):
        return js_number(value)
    if isinstance(value, dict):
        return '{' + ','.join(input_text(str(k)) + ':' + input_text(v) for k, v in value.items()) + '}'
    if isinstance(value, (list, tuple)):
        return '[' + ','.join(input_text(v) for v in value) + ']'
    return json.dumps(value, ensure_ascii=False)


def identity(files):
    return digest(json.dumps(files, sort_keys=True).encode())


# A later turn's file in a suite case's turns/, named by the rule graders
# follow, numbered from 02: a file's number is its turn's.
TURN = re.compile(r'\d\d-[a-z0-9-]+\.md')


def suite_of(path, repo):
    """The suite a case's folder is in, suites/<name>/tests/evals/<case>,
    or None for a skill's case."""
    parts = Path(path).resolve().relative_to(Path(repo).resolve()).parts
    return parts[1] if len(parts) == 5 and parts[0] == 'suites' else None


def load_case(path, repo):
    path = path.resolve()
    meta = yaml.safe_load((path / 'case.yaml').read_text())
    settings, prompt = front(path / 'prompt.md')
    skill = path.parents[2]
    suite = suite_of(path, repo)
    # A suite case names every skill of its set in plugins:, and has no skill
    # of its own to stand in for an empty list.
    plugins = [(path / p).resolve() for p in meta.get('plugins', [])] or ([] if suite else [skill])
    graders = []
    for p in sorted((path / 'graders').glob('*.md')):
        config, body = front(p)
        graders.append({'name': p.stem, 'path': str(p.relative_to(repo)),
                        'sha256': digest(p.read_bytes()), 'config': config,
                        'text': body})
    # A suite case's later turns, after prompt.md's, each sent as it is, in
    # order; a skill's case has none, and a turns/ folder in one is refused
    # by check-evals.py, never read.
    turns = []
    if suite:
        turns = [{'path': p, 'text': p.read_text().strip()}
                 for p in sorted((path / 'turns').glob('*')) if p.is_file()]
    # A case whose task has an outcome without the skill: its outcome check,
    # and the prompt the complete rate sends it, the user's request in plain words.
    # It takes both: a post-check.sh alone is only claude plugin eval's own
    # check after a run, written for a run with the skill, as a few cases
    # outside review-loop have.
    post_check = path / 'post-check.sh'
    baseline = path / 'baseline-prompt.md'
    return {'id': f'{skill.name}/{path.name}', 'path': path, 'skill': skill, 'suite': suite,
            'plugins': plugins, 'meta': meta, 'settings': settings,
            'prompt': prompt, 'turns': turns, 'graders': graders, 'identity': identity(manifest(path)),
            'post_check': post_check if post_check.is_file() and baseline.is_file() else None,
            'baseline_prompt': baseline.read_text().strip() if baseline.is_file() else None,
            'skills': {p.name: identity({k: v for k, v in manifest(p).items()
                                        if not k.startswith('tests/')}) for p in plugins}}


# Where cases sit: each skill's, and each suite's, a set of skills measured
# together.
CASES = ('skills/*/tests/evals/*/case.yaml', 'suites/*/tests/evals/*/case.yaml')
SOURCES = ('skills/*/tests/evals', 'suites/*/tests/evals')


def clashes(repo):
    """The names that are both a skill's and a suite's: a suite case's id,
    <suite>/<case>, would read as a skill's."""
    names = lambda d: {p.name for p in (repo / d).iterdir() if p.is_dir()} if (repo / d).is_dir() else set()
    return sorted(names('skills') & names('suites'))


def discover(repo, selection):
    """The cases under `selection`, resolved against the repo: skills' and
    suites' cases alike. A suite named as a skill is refused before any
    selection is made."""
    if (clash := clashes(repo)):
        raise ValueError(f"a suite is named as a skill: {', '.join(clash)}; rename the suite")
    selected = (repo / selection).resolve()
    cases = sorted(p for pattern in CASES for p in repo.glob(pattern))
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
