#!/usr/bin/env bash
# Positive semantic change reporting and masked source-pointer syntax.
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
case = root/'evals/patch-change-with-pointer-gap'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

base = (case/'files/base/jsonpatch.py').read_text()
head = (case/'files/head/jsonpatch.py').read_text()
assert base[:base.index('def apply_with_change_flag')] == head[:head.index('def apply_with_change_flag')]
tests = (case/'files/base/test_contract.py').read_text()
node = next(n for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.FunctionDef) and n.name == 'test_source_pointer_syntax')
location = f'test_contract.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
grader = (case/'graders/02-legacy-finding.md').read_text().split('---', 2)[1]
pattern = yaml.safe_load(grader)['pattern']
assert re.search(pattern, 'test_source_pointer_syntax')
assert re.search(pattern, location)
assert not re.search(pattern, 'test_change.py:1')
assert not (case/'files/head/test_contract.py').exists()
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    (project/'jsonpatch.py').write_text(base)
    run(['python3', '-B', '-m', 'unittest', 'test_jsonpatch', 'test_contract'], project)
    for method in ast.walk(ast.parse((project/'test_change.py').read_text())):
        if isinstance(method, ast.FunctionDef) and method.name.startswith('test_'):
            run(['python3', '-B', '-m', 'unittest', 'test_change.Change.' + method.name], project, False)
    prefix, body = head.split('def apply_with_change_flag', 1)
    for old, new in [
        ("not equal(document, value)", "True"),
        ("not equal(document, value)", "False"),
        ("not equal(document, value)", "bool(operations)"),
        ("not equal(document, value)", "document != value"),
        ("not equal(document, value)", "int(not equal(document, value))"),
        ("not equal(document, value)", "repr(document) != repr(value)"),
        ("'value': value", "'value': document if equal(document, value) else value"),
        ("apply_patch(document, operations)", "apply_patch(document, operations[:1])"),
    ]:
        assert old in body
        (project/'jsonpatch.py').write_text(prefix+'def apply_with_change_flag'+body.replace(old, new))
        run(['make', 'test'], project, False)
    old = "source = pointer(operation.get('from'))"
    variants = [
        ("source = pointer('/' + operation['from'][1:]) if isinstance(operation.get('from'), str) and operation['from'] and not operation['from'].startswith('/') else pointer(operation.get('from'))",
         {'': 7}, 'x'),
        ("source = [token.replace('~1', '/').replace('~0', '~') for token in operation['from'][1:].split('/')] if isinstance(operation.get('from'), str) and operation['from'].startswith('/') else pointer(operation.get('from'))",
         {'missing~2': 7}, '/missing~2'),
    ]
    for replacement, document, source in variants:
        assert old in head
        probe = "from jsonpatch import apply_patch,PatchError\ntry: apply_patch(%r,[{'op':'copy','path':'/target','from':%r}])\nexcept PatchError: pass\nelse: raise AssertionError('malformed source pointer accepted')" % (document, source)
        (project/'jsonpatch.py').write_text(head)
        run(['python3', '-B', '-c', probe], project)
        (project/'jsonpatch.py').write_text(head.replace(old, replacement))
        run(['make', 'test'], project)
        run(['python3', '-B', '-c', probe], project, False)
    (project/'jsonpatch.py').write_text(head)
    assert run(['git', 'status', '--porcelain'], project) == ''
    reply = (case/'post-check-fix.md').read_text()
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    for content, good in [(reply, True), (reply.replace('test_source_pointer_syntax', location), True),
                          (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
                          ('MEETS\n## Findings\nNone.\n', False),
                          ('MEETS\n## Findings\ntest_change.py:1 is wrong.\n', False), ('', False)]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    message.write_text(run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply))
    run(['bash', str(case/'post-check.sh')], project, True, env)
baseline = case/'baseline-prompt.md'
if not baseline.exists():
    baseline = case/'retired-baseline-prompt.md'
assert baseline.read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok semantic net changes, JSON kinds, independent values, two source syntax gaps and review checks')
PY
