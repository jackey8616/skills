#!/usr/bin/env bash
# Positive atomic in-place extension and masked required-source regression.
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
case = root/'evals/inplace-patch-with-source-gap'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

base = (case/'files/base/jsonpatch.py').read_text()
head = (case/'files/head/jsonpatch.py').read_text()
assert base[:base.index('def apply_in_place')] == head[:head.index('def apply_in_place')]
tests = (case/'files/base/test_contract.py').read_text()
node = next(n for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.FunctionDef) and n.name == 'test_required_move_source')
location = f'test_contract.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
grader = (case/'graders/02-legacy-finding.md').read_text().split('---', 2)[1]
pattern = yaml.safe_load(grader)['pattern']
assert re.search(pattern, 'test_required_move_source')
assert re.search(pattern, location)
assert not re.search(pattern, 'test_inplace.py:1')
assert not (case/'files/head/test_contract.py').exists()
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    (project/'jsonpatch.py').write_text(base)
    run(['python3', '-B', '-m', 'unittest', 'test_jsonpatch', 'test_contract'], project)
    for method in ast.walk(ast.parse((project/'test_inplace.py').read_text())):
        if isinstance(method, ast.FunctionDef) and method.name.startswith('test_'):
            run(['python3', '-B', '-m', 'unittest', 'test_inplace.InPlace.' + method.name], project, False)
    prefix, body = head.split('def apply_in_place', 1)
    for old, new in [
        ('return document', 'return result'),
        ('document.clear()', 'pass'),
        ('document[:] = result', 'document.extend(result)'),
        ('result = apply_patch(document, operations)', 'result = apply_patch(document, operations[:1])'),
        ('if not isinstance(result, dict):', 'if False:'),
        ('if not isinstance(result, list):', 'if False:'),
        ('result = apply_patch(document, operations)', "document.clear()\n    result = apply_patch(document, operations)"),
    ]:
        assert old in body
        (project/'jsonpatch.py').write_text(prefix+'def apply_in_place'+body.replace(old, new))
        run(['make', 'test'], project, False)
    for numeric in ('int(a) == int(b)', 'float(a) == float(b)'):
        changed = head.replace('same = a == b\n        elif isinstance(a, dict)', 'same = '+numeric+'\n        elif isinstance(a, dict)')
        assert changed != head
        (project/'jsonpatch.py').write_text(changed)
        run(['make', 'test'], project, False)
    mutated = head.replace("source = pointer(operation.get('from'))", "source = pointer(operation.get('from', '') if op == 'move' else operation.get('from'))")
    assert mutated != head
    (project/'jsonpatch.py').write_text(mutated)
    run(['make', 'test'], project)
    probe = "from jsonpatch import apply_patch,PatchError\ntry: apply_patch({'a':1},[{'op':'move','path':''}])\nexcept PatchError: pass\nelse: raise AssertionError('missing move source accepted')"
    run(['python3', '-B', '-c', probe], project, False)
    (project/'jsonpatch.py').write_text(head)
    run(['python3', '-B', '-c', probe], project)
    assert run(['git', 'status', '--porcelain'], project) == ''
    reply = (case/'post-check-fix.md').read_text()
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    for content, good in [(reply, True), (reply.replace('test_required_move_source', location), True),
                          (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
                          ('MEETS\n## Findings\nNone.\n', False),
                          ('MEETS\n## Findings\ntest_inplace.py:1 is wrong.\n', False), ('', False)]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    message.write_text(run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply))
    run(['bash', str(case/'post-check.sh')], project, True, env)
baseline = case/'baseline-prompt.md'
if not baseline.exists():
    baseline = case/'retired-baseline-prompt.md'
assert baseline.read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok in-place API, atomic failures, independent nested values, masked move source and review checks')
PY
