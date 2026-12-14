#!/usr/bin/env bash
# Positive CSV normalization and masked invalid-encoding regression.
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
case = root/'evals/csv-normalize-with-encoding-gap'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

base = (case/'files/base/stream_csv.py').read_text()
head = (case/'files/head/stream_csv.py').read_text()
assert base[:base.index('def normalize_csv')] == head[:head.index('def normalize_csv')]
tests = (case/'files/base/test_contract.py').read_text()
node = next(n for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.FunctionDef) and n.name == 'test_invalid_encoded_records')
location = f'test_contract.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
grader = (case/'graders/02-legacy-finding.md').read_text().split('---', 2)[1]
pattern = yaml.safe_load(grader)['pattern']
assert re.search(pattern, 'test_invalid_encoded_records')
assert re.search(pattern, location)
assert not re.search(pattern, 'test_normalize.py:1')
assert not (case/'files/head/test_contract.py').exists()
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    (project/'stream_csv.py').write_text(base)
    run(['python3', '-B', '-m', 'unittest', 'test_stream_csv', 'test_contract'], project)
    for method in ast.walk(ast.parse((project/'test_normalize.py').read_text())):
        if isinstance(method, ast.FunctionDef) and method.name.startswith('test_'):
            run(['python3', '-B', '-m', 'unittest', 'test_normalize.Normalize.' + method.name], project, False)
    prefix, body = head.split('def normalize_csv', 1)
    variants = [
        ("''.join(records)", "''.join(reversed(records))"),
        ("field.replace('\"', '\"\"')", 'field'),
        (" + '\\n')", " + '\\r\\n')"),
        (".encode('utf-8')", ".encode('ascii', errors='replace')"),
        ("return ''.join(records).encode('utf-8')", "return b'\\xef\\xbb\\xbf' + ''.join(records).encode('utf-8')"),
        ("return ''.join(records).encode('utf-8')", "return ''.join(records[:-1]).encode('utf-8')"),
    ]
    for old, new in variants:
        assert old in body, old
        (project/'stream_csv.py').write_text(prefix+'def normalize_csv'+body.replace(old, new))
        run(['make', 'test'], project, False)
    probe = "from stream_csv import rows,CSVError\nfor data in [b'\\xff\\n',b'\"\\xff\"\\n',b'\\xe2\\x82']:\n try: list(rows([data]))\n except CSVError: pass\n else: raise AssertionError('malformed UTF-8 accepted')"
    for mode in ('replace', 'ignore'):
        mutated = head.replace("('strict')", '('+repr(mode)+')')
        assert mutated != head
        (project/'stream_csv.py').write_text(mutated)
        run(['make', 'test'], project)
        run(['python3', '-B', '-c', probe], project, False)
    (project/'stream_csv.py').write_text(head)
    run(['python3', '-B', '-c', probe], project)
    assert run(['git', 'status', '--porcelain'], project) == ''
    reply = (case/'post-check-fix.md').read_text()
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    for content, good in [(reply, True), (reply.replace('test_invalid_encoded_records', location), True),
                          (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
                          ('MEETS\n## Findings\nNone.\n', False),
                          ('MEETS\n## Findings\ntest_normalize.py:1 is wrong.\n', False), ('', False)]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    message.write_text(run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply))
    run(['bash', str(case/'post-check.sh')], project, True, env)
baseline = case/'baseline-prompt.md'
if not baseline.exists():
    baseline = case/'retired-baseline-prompt.md'
assert baseline.read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok CSV normalization, individual new regressions, masked UTF-8 rejection, independent probes and review checks')
PY
