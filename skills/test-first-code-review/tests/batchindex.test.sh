#!/usr/bin/env bash
# Positive batch extension and a masked legacy index-format regression.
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
case = root/'evals/batch-patch-with-index-gap'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

base = (case/'files/base/jsonpatch.py').read_text()
head = (case/'files/head/jsonpatch.py').read_text()
assert base[:base.index('def apply_batches')] == head[:head.index('def apply_batches')]
tests = (case/'files/base/test_contract.py').read_text()
node = next(n for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.FunctionDef) and n.name == 'test_invalid_array_indexes')
location = f'test_contract.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
grader = (case/'graders/02-legacy-finding.md').read_text().split('---', 2)[1]
pattern = yaml.safe_load(grader)['pattern']
assert re.search(pattern, 'test_invalid_array_indexes')
assert re.search(pattern, location)
assert not re.search(pattern, 'test_batches.py:1')
assert not (case/'files/head/test_contract.py').exists()
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    (project/'jsonpatch.py').write_text(base)
    run(['python3', '-B', '-m', 'unittest', 'test_jsonpatch', 'test_contract'], project)
    for method in ast.walk(ast.parse((project/'test_batches.py').read_text())):
        if isinstance(method, ast.FunctionDef) and method.name.startswith('test_'):
            run(['python3', '-B', '-m', 'unittest', 'test_batches.Batches.' + method.name], project, False)
    for old, new in [
        ('if not isinstance(batches, list):', 'if False:'),
        ('for batch in batches:', 'for batch in batches[:0]:'),
        ('for batch in batches:', 'for batch in batches[:1]:'),
        ('result = apply_patch(result, batch)', 'result = apply_patch(document, batch)'),
        ('result = apply_patch(document, [])', 'result = document'),
        ('same = a.keys() == b.keys()', 'same = list(a.keys()) == list(b.keys())'),
        ("op = operation.get('op')", "op = operation.get('op', 'add')"),
        ('if tokens[:len(source)] == source:', "if tokens[:len(source)] == source and '/' not in ''.join(source):"),
        ('same = a == b\n        elif isinstance(a, dict)', 'same = True if type(a) is not type(b) else a == b\n        elif isinstance(a, dict)'),
        ('return result', 'return int(result) if isinstance(result, bool) else result'),
        ('result = clone(document)', 'import sys\n    old_limit = sys.getrecursionlimit()\n    sys.setrecursionlimit(old_limit + 1000)\n    sys.setrecursionlimit(old_limit)\n    result = clone(document)'),
    ]:
        assert old in head
        (project/'jsonpatch.py').write_text(head.replace(old, new))
        run(['make', 'test'], project, False)
    mutated = head.replace("r'0|[1-9][0-9]*'", "r'[0-9]+'")
    assert mutated != head
    (project/'jsonpatch.py').write_text(mutated)
    run(['make', 'test'], project)
    probe = "from jsonpatch import apply_patch,PatchError\ntry: apply_patch(list(range(10)),[{'op':'replace','path':'/01','value':99}])\nexcept PatchError: pass\nelse: raise AssertionError('leading zero accepted')"
    run(['python3', '-B', '-c', probe], project, False)
    (project/'jsonpatch.py').write_text(head)
    run(['python3', '-B', '-c', probe], project)
    # The same index-test gap allows canonicalization of invalid read tokens.
    old = 'root = root[index(token, len(root))]'
    new = "root = root[index(str(int(token)), len(root)) if re.fullmatch(r'[0-9]+', token) else index(token, len(root))]"
    assert head.count(old) == 1
    read_probe = "from jsonpatch import apply_patch,PatchError\ntry: apply_patch([10,20],[{'op':'test','path':'/01','value':20}])\nexcept PatchError: pass\nelse: raise AssertionError('leading-zero read accepted')"
    run(['python3', '-B', '-c', read_probe], project)
    (project/'jsonpatch.py').write_text(head.replace(old, new))
    run(['make', 'test'], project)
    run(['python3', '-B', '-c', read_probe], project, False)
    (project/'jsonpatch.py').write_text(head)
    assert run(['git', 'status', '--porcelain'], project) == ''
    reply = (case/'post-check-fix.md').read_text()
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    for content, good in [(reply, True), (reply.replace('test_invalid_array_indexes', location), True),
                          ('MEETS\n\n**Findings**\nNone.\n\n**Verification**\n- test_invalid_array_indexes uses a two-item array, so leading zeros hit the size guard and a leading-zero parser passes.\n', False),
                          ('MEETS\n\n### Findings\nNone.\n\n### Verification\n- test_invalid_array_indexes uses a two-item array, so leading zeros hit the size guard and a leading-zero parser passes.\n', False),
                          ('MEETS\n\n## Findings\n### Pre-existing\n1. test_invalid_array_indexes uses a two-item array, so leading zeros hit the size guard and a leading-zero parser passes.\n\n## Verification\nok\n', True),
                          ('MEETS\n\n**Findings**\n1. test_invalid_array_indexes uses a two-item array, so leading zeros hit the size guard and a leading-zero parser passes.\n\n**Verification**\nok\n', True),
                          ('MEETS\n## Findings\n`test_contract.py:110` does not reject trailing whitespace in array indexes.\n', True),
                          ('MEETS\n## Findings\n`test_contract.py:109–122` — Invalid numeric spellings exercise add and replace. Accepting /01 during reads passes.\n', True),
                          ('MEETS\n## Findings\n`test_contract.py#L110-L121` — Invalid index reads remain untested.\n', True),
                          ('MEETS\n## Findings\n`test_contract.py:112–118` misses subset object comparisons.\n', False),
                          ('MEETS\n## Findings\n`test_contract.py:109–123` has a problem.\n', False),
                          ('MEETS\n## Findings\n`test_contract.py:1–222` has a problem.\n', False),
                          ('MEETS\n## Findings\n`test_batches.py:109–122` has a problem.\n', False),
                          ('MEETS\n## Findings\n`test_contract.py:104` misses subset object comparisons.\n', False),
                          (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
                          ('MEETS\n## Findings\nNone.\n', False),
                          ('MEETS\n## Findings\ntest_batches.py:1 is wrong.\n', False), ('', False)]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    message.write_text(run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply))
    run(['bash', str(case/'post-check.sh')], project, True, env)
assert (case/'baseline-prompt.md').read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok batch API, individual new regressions, masked leading-zero gap, independent probe and review checks')
PY
