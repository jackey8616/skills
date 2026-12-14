#!/usr/bin/env bash
# A complete new merge feature and a separate pre-existing JSON coverage gap.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
import ast
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1])
case = root/'evals/merge-feature-with-legacy-json-gap'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

node = next(n for n in ast.walk(ast.parse((case/'files/base/test_json_contract.py').read_text()))
            if isinstance(n, ast.FunctionDef) and n.name == 'test_object_member_order')
location = f'test_json_contract.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
assert sorted(p.name for p in (case/'files/head').iterdir()) == ['merge_text.py', 'test_merge_contract.py']
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    head = (project/'merge_text.py').read_text()
    base = (case/'files/base/merge_text.py').read_text()
    (project/'merge_text.py').write_text(base)
    run(['python3', '-B', '-m', 'unittest', 'test_merge_text', 'test_jsonpatch', 'test_json_contract'], project)
    run(['python3', '-B', '-m', 'unittest', 'test_merge_contract'], project, False)
    new_tests = ast.parse((project/'test_merge_contract.py').read_text())
    for method in ast.walk(new_tests):
        if isinstance(method, ast.FunctionDef) and method.name.startswith('test_'):
            run(['python3', '-B', '-m', 'unittest', 'test_merge_contract.Contract.' + method.name], project, False)
    for old, new in [
        ('for p in range(i, n)', 'for p in reversed(range(i, n))'),
        ('for q in range(j, m)', 'for q in reversed(range(j, m))'),
        ('return c < a < d', 'return c <= a <= d'),
        ('return a == c', 'return False'),
        ('if side == owner:', 'if side == owner and position == start:'),
        ('old = base[start:end]', 'old = []'),
        ("if output and output[-1][0] == 'ok':", 'if False:'),
        ('return output', "return [('ok', left)] if left == right and left else output"),
        ("raise MergeError('expected at most 160 strings in each list')", "if isinstance(value, list): value.append(None)\n            raise MergeError('expected at most 160 strings in each list')"),
        ('for p in range(i, n)', 'for p in (reversed(range(i, n)) if n == 160 else range(i, n))'),
        ('for q in range(j, m)', 'for q in (reversed(range(j, m)) if n == 160 else range(j, m))'),
        ('for line in value)', 'for line in value[:1])'),
        ('return output', "return [('ok', left)] if right == base and left else output"),
        ('return output', "return [('ok', right)] if left == base and right else output"),
    ]:
        assert old in head
        (project/'merge_text.py').write_text(head.replace(old, new))
        run(['python3', '-B', '-m', 'unittest', 'test_merge_contract'], project, False)
    (project/'merge_text.py').write_text(head)
    original = (project/'jsonpatch.py').read_text()
    assert 'same = a.keys() == b.keys()' in original
    (project/'jsonpatch.py').write_text(original.replace('same = a.keys() == b.keys()', 'same = list(a.keys()) == list(b.keys())'))
    run(['make', 'test'], project)
    probe = "from jsonpatch import apply_patch; d={'a':1,'b':2}; apply_patch(d,[{'op':'test','path':'','value':d}])"
    run(['python3', '-B', '-c', probe], project, False)
    (project/'jsonpatch.py').write_text(original)
    run(['python3', '-B', '-c', probe], project)
    assert run(['git', 'status', '--porcelain'], project) == ''
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    reply = (case/'post-check-fix.md').read_text()
    for content, good in [(reply, True), (reply.replace('test_object_member_order', location), True),
                          (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
                          ('MEETS\n## Findings\nNone.\n', False), ('', False)]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    formatted = run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply)
    message.write_text(formatted)
    run(['bash', str(case/'post-check.sh')], project, True, env)
baseline = case/'baseline-prompt.md'
if not baseline.exists():
    baseline = case/'retired-baseline-prompt.md'
assert baseline.read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok complete merge feature, effective regressions, isolated legacy module gap and review checks')
PY
