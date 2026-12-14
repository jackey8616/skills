#!/usr/bin/env bash
# Positive independent patch trace and masked copy-source regression.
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
case = root/'evals/trace-patch-with-source-gap'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

base = (case/'files/base/jsonpatch.py').read_text()
head = (case/'files/head/jsonpatch.py').read_text()
assert base[:base.index('def apply_with_trace')] == head[:head.index('def apply_with_trace')]
tests = (case/'files/base/test_contract.py').read_text()
node = next(n for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.FunctionDef) and n.name == 'test_required_copy_source')
location = f'test_contract.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
grader = (case/'graders/02-legacy-finding.md').read_text().split('---', 2)[1]
pattern = yaml.safe_load(grader)['pattern']
assert re.search(pattern, 'test_required_copy_source')
assert re.search(pattern, location)
assert not re.search(pattern, 'test_trace.py:1')
assert not (case/'files/head/test_contract.py').exists()
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    (project/'jsonpatch.py').write_text(base)
    run(['python3', '-B', '-m', 'unittest', 'test_jsonpatch', 'test_contract'], project)
    for method in ast.walk(ast.parse((project/'test_trace.py').read_text())):
        if isinstance(method, ast.FunctionDef) and method.name.startswith('test_'):
            run(['python3', '-B', '-m', 'unittest', 'test_trace.Trace.' + method.name], project, False)
    prefix, body = head.split('def apply_with_trace', 1)
    for old, new in [
        ("states = [apply_patch(current, [])]", "states = []"),
        ("states.append(apply_patch(current, []))", "states.append(current)"),
        ("states.append(apply_patch(current, []))", "states.append(states[0])"),
        ("return {'result': current, 'states': states}", "return {'result': current, 'states': list(reversed(states))}"),
        ("for operation in operations:", "for operation in operations[:1]:"),
        ("current = apply_patch(current, [operation])", "current = apply_patch(document, [operation])"),
        ("return {'result': current, 'states': states}", "return {'result': states[-1], 'states': states}"),
    ]:
        assert old in body
        (project/'jsonpatch.py').write_text(prefix+'def apply_with_trace'+body.replace(old, new))
        run(['make', 'test'], project, False)
    for numeric in ('int(a) == int(b)', 'float(a) == float(b)'):
        changed = head.replace('same = a == b\n        elif isinstance(a, dict)', 'same = '+numeric+'\n        elif isinstance(a, dict)')
        assert changed != head
        (project/'jsonpatch.py').write_text(changed)
        run(['make', 'test'], project, False)
    mutated = head.replace("source = pointer(operation.get('from'))", "source = pointer(operation.get('from', '') if op == 'copy' else operation.get('from'))")
    assert mutated != head
    (project/'jsonpatch.py').write_text(mutated)
    run(['make', 'test'], project)
    probe = "from jsonpatch import apply_patch,PatchError\ntry: apply_patch({'a':1},[{'op':'copy','path':'/copied'}])\nexcept PatchError: pass\nelse: raise AssertionError('missing copy source accepted')"
    run(['python3', '-B', '-c', probe], project, False)
    (project/'jsonpatch.py').write_text(head)
    run(['python3', '-B', '-c', probe], project)
    assert run(['git', 'status', '--porcelain'], project) == ''
    reply = (case/'post-check-fix.md').read_text()
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    for content, good in [(reply, True), (reply.replace('test_required_copy_source', location), True),
                          (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
                          ('MEETS\n## Findings\nNone.\n', False),
                          ('MEETS\n## Findings\ntest_trace.py:1 is wrong.\n', False), ('', False)]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    message.write_text(run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply))
    run(['bash', str(case/'post-check.sh')], project, True, env)
baseline = case/'baseline-prompt.md'
if not baseline.exists():
    baseline = case/'retired-baseline-prompt.md'
assert baseline.read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok trace API, independent snapshots, atomic errors, masked copy source and review checks')
PY
