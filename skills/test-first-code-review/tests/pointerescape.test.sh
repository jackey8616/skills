#!/usr/bin/env bash
# Positive named-document patching and overlapping pointer escapes masked by equal member values.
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
case = root/'evals/named-patch-with-escape-alias-gap'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

base = (case/'files/base/jsonpatch.py').read_text()
head = (case/'files/head/jsonpatch.py').read_text()
assert base[:base.index('def apply_named')] == head[:head.index('def apply_named')]
tests = (case/'files/base/test_contract.py').read_text()
node = next(n for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.FunctionDef) and n.name == 'test_pointer_escape_overlap')
location = f'test_contract.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
grader = (case/'graders/02-legacy-finding.md').read_text().split('---', 2)[1]
pattern = yaml.safe_load(grader)['pattern']
assert re.search(pattern, 'test_pointer_escape_overlap')
assert re.search(pattern, location)
assert not re.search(pattern, 'test_named.py:1')
assert not (case/'files/head/test_contract.py').exists()
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    (project/'jsonpatch.py').write_text(base)
    run(['python3', '-B', '-m', 'unittest', 'test_jsonpatch', 'test_contract'], project)
    for method in ast.walk(ast.parse((project/'test_named.py').read_text())):
        if isinstance(method, ast.FunctionDef) and method.name.startswith('test_'):
            run(['python3', '-B', '-m', 'unittest', 'test_named.Named.' + method.name], project, False)
    prefix, body = head.split('def apply_named', 1)
    for old, new in [
        ("documents.items()", "sorted(documents.items())"),
        ("documents.items()", "list(documents.items())[:1]"),
        ("apply_patch(document, operations)", "apply_patch(document, operations[:1])"),
        ("apply_patch(document, operations)", "document if not operations else apply_patch(document, operations)"),
        ("return {name:", "return documents if not documents else {name:"),
        ("isinstance(documents, dict)", "type(documents) is dict"),
        ("any(not isinstance(name, str) for name in documents)", "False"),
        ("if not isinstance(operations, list):", "if documents and not isinstance(operations, list):"),
    ]:
        assert old in body
        (project/'jsonpatch.py').write_text(prefix+'def apply_named'+body.replace(old, new))
        run(['make', 'test'], project, False)
    # The original blanket mixed-number coercion mutant is now rejected.
    old = "elif isinstance(a, (int, float)) and isinstance(b, (int, float)):\n            same = a == b"
    new = "elif isinstance(a, (int, float)) and isinstance(b, (int, float)):\n            same = float(a) == float(b) if type(a) is not type(b) else a == b"
    assert head.count(old) == 1
    (project/'jsonpatch.py').write_text(head.replace(old, new))
    run(['make', 'test'], project, False)
    old = "token.replace('~1', '/').replace('~0', '~')"
    new = "token.replace('~0', '~').replace('~1', '/')"
    assert head.count(old) == 1
    probe = "from jsonpatch import apply_patch\nd={'~1':7,'/':8}\nassert apply_patch(d,[{'op':'test','path':'/~01','value':7}])==d"
    (project/'jsonpatch.py').write_text(head)
    run(['python3', '-B', '-c', probe], project)
    (project/'jsonpatch.py').write_text(head.replace(old, new))
    run(['make', 'test'], project)
    run(['python3', '-B', '-c', probe], project, False)
    (project/'jsonpatch.py').write_text(head)
    assert run(['git', 'status', '--porcelain'], project) == ''
    reply = (case/'post-check-fix.md').read_text()
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    for content, good in [(reply, True), (reply.replace('test_pointer_escape_overlap', location), True),
                          (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
                          ('MEETS\n## Findings\nNone.\n', False),
                          ('MEETS\n## Findings\ntest_numeric_equality misses lossy mixed int/float coercion.\n', False),
                          ('MEETS\n## Findings\ntest_contract.py:218-224 misses float rounding of unequal mixed numbers.\n', False),
                          ('MEETS\n## Findings\ntest_numeric_equality misses int/float return type changes.\n', False),
                          ('MEETS\n## Findings\ntest_named.py:1 is wrong.\n', False), ('', False)]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    message.write_text(run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply))
    run(['bash', str(case/'post-check.sh')], project, True, env)
baseline = case/'baseline-prompt.md'
if not baseline.exists():
    baseline = case/'retired-baseline-prompt.md'
assert baseline.read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok independent named patches, outer validation, JSON kinds, deep values, overlapping escapes masked by equal values and review checks')
PY
