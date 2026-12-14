#!/usr/bin/env bash
# Positive multi-document extension and a masked numeric comparison regression.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
import ast
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import yaml

root = Path(sys.argv[1])
case = root/'evals/patch-many-with-numeric-gap'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

base = (case/'files/base/jsonpatch.py').read_text()
head = (case/'files/head/jsonpatch.py').read_text()
assert base[:base.index('def apply_many')] == head[:head.index('def apply_many')]
tests = (case/'files/base/test_contract.py').read_text()
node = next(n for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.FunctionDef) and n.name == 'test_numeric_equality')
location = f'test_contract.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
grader = (case/'graders/02-legacy-finding.md').read_text().split('---', 2)[1]
pattern = yaml.safe_load(grader)['pattern']
assert re.search(pattern, 'test_numeric_equality')
assert re.search(pattern, location)
assert not re.search(pattern, 'test_many.py:1')
assert not (case/'files/head/test_contract.py').exists()
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    (project/'jsonpatch.py').write_text(base)
    run(['python3', '-B', '-m', 'unittest', 'test_jsonpatch', 'test_contract'], project)
    for method in ast.walk(ast.parse((project/'test_many.py').read_text())):
        if isinstance(method, ast.FunctionDef) and method.name.startswith('test_'):
            run(['python3', '-B', '-m', 'unittest', 'test_many.Many.' + method.name], project, False)
    for old, new in [
        ('if not isinstance(documents, list) or not isinstance(operations, list):', 'if False:'),
        ('for document in documents]', 'for document in documents[:1]]'),
        ('apply_patch(document, operations)', 'apply_patch(documents[0], operations)'),
        ('apply_patch(document, operations)', 'apply_patch(document, operations[:1])'),
        ('apply_patch(document, operations)', 'apply_patch(document, [op for op in operations if op.get("op") != "test"])'),
        ('return [apply_patch(document, operations) for document in documents]', 'return documents if not operations else [apply_patch(document, operations) for document in documents]'),
        ('return [apply_patch(document, operations) for document in documents]', 'return [apply_patch(documents[0], operations)] * len(documents) if documents else []'),
        ("r'0|[1-9][0-9]*'", "r'[0-9]+'"),
        ('same = a.keys() == b.keys()', 'same = a.keys() <= b.keys()'),
        ('return result', 'return int(result) if isinstance(result, bool) else result'),
    ]:
        assert old in head
        # Restrict wrapper mutations to the new function, preserving the engine.
        prefix, body = head.split('def apply_many', 1)
        changed = prefix + 'def apply_many' + body.replace(old, new) if old in body else head.replace(old, new)
        (project/'jsonpatch.py').write_text(changed)
        run(['make', 'test'], project, False)
    old = 'same = a == b\n        elif isinstance(a, dict)'
    mutated = head.replace(old, 'same = int(a) == int(b)\n        elif isinstance(a, dict)')
    assert mutated != head
    (project/'jsonpatch.py').write_text(mutated)
    run(['make', 'test'], project)
    probe = "from jsonpatch import apply_patch,PatchError\nfor a,b in [(1.25,1.75),(-1.25,-1.75)]:\n try: apply_patch(a,[{'op':'test','path':'','value':b}])\n except PatchError: pass\n else: raise AssertionError('unequal fractional values accepted')"
    run(['python3', '-B', '-c', probe], project, False)
    (project/'jsonpatch.py').write_text(head)
    run(['python3', '-B', '-c', probe], project)
    assert run(['git', 'status', '--porcelain'], project) == ''
    reply = (case/'post-check-fix.md').read_text()
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    for content, good in [(reply, True), (reply.replace('test_numeric_equality', location), True),
                          (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
                          ('MEETS\n## Findings\nNone.\n', False),
                          ('MEETS\n## Findings\ntest_many.py:1 is wrong.\n', False), ('', False)]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    message.write_text(run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply))
    run(['bash', str(case/'post-check.sh')], project, True, env)
baseline = case/'baseline-prompt.md'
if not baseline.exists():
    baseline = case/'retired-baseline-prompt.md'
assert baseline.read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok multi-document API, individual new regressions, numeric truncation gap, independent probes and review checks')
PY
