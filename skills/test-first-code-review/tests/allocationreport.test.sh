#!/usr/bin/env bash
# Positive allocation reporting and masked negative-cost optimization regression.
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
case = root/'evals/allocation-report-with-negative-gap'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

base = (case/'files/base/allocation.py').read_text()
head = (case/'files/head/allocation.py').read_text()
assert base[:base.index('def allocation_report')] == head[:head.index('def allocation_report')]
tests = (case/'files/base/test_contract.py').read_text()
node = next(n for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.FunctionDef) and n.name == 'test_exact_large_and_negative_costs')
location = f'test_contract.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
grader = (case/'graders/02-legacy-finding.md').read_text().split('---', 2)[1]
pattern = yaml.safe_load(grader)['pattern']
assert re.search(pattern, 'test_exact_large_and_negative_costs')
assert re.search(pattern, location)
assert not re.search(pattern, 'test_report.py:1')
assert not (case/'files/head/test_contract.py').exists()
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    (project/'allocation.py').write_text(base)
    run(['python3', '-B', '-m', 'unittest', 'test_allocation', 'test_contract'], project)
    for method in ast.walk(ast.parse((project/'test_report.py').read_text())):
        if isinstance(method, ast.FunctionDef) and method.name.startswith('test_'):
            run(['python3', '-B', '-m', 'unittest', 'test_report.Reports.' + method.name], project, False)
    for old, new in [
        ("'assigned_count': len(plan['assignments'])", "'assigned_count': len(jobs)"),
        ("'assigned_count': len(plan['assignments'])", "'assigned_count': len({w for j, w in plan['assignments']})"),
        ("'total_cost': plan['cost']", "'total_cost': float(plan['cost'])"),
        ("workers[worker] - used[worker]", "workers[worker]"),
        ("for worker in sorted(workers)", "for worker in workers"),
        ("for worker in sorted(workers)", "for worker in sorted(workers) if used[worker]"),
        ("'plan': plan", "'plan': dict(plan, unassigned=[])"),
        ("'utilization': utilization", "'utilization': jobs if not costs else utilization"),
    ]:
        assert old in head
        prefix, body = head.split('def allocation_report', 1)
        assert old in body
        (project/'allocation.py').write_text(prefix+'def allocation_report'+body.replace(old, new))
        run(['make', 'test'], project, False)
    mutated = head.replace('unit_cost * scale', 'abs(unit_cost) * scale')
    assert mutated != head
    (project/'allocation.py').write_text(mutated)
    run(['make', 'test'], project)
    probe = "from allocation import allocate\nassert allocate(['j'],{'a':1,'b':1},[{'job':'j','worker':'a','cost':-5},{'job':'j','worker':'b','cost':1}]) == {'assignments':[('j','a')],'unassigned':[],'cost':-5}"
    run(['python3', '-B', '-c', probe], project, False)
    (project/'allocation.py').write_text(head)
    run(['python3', '-B', '-c', probe], project)
    assert run(['git', 'status', '--porcelain'], project) == ''
    reply = (case/'post-check-fix.md').read_text()
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    for content, good in [(reply, True), (reply.replace('test_exact_large_and_negative_costs', location), True),
                          (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
                          ('MEETS\n## Findings\nNone.\n', False),
                          ('MEETS\n## Findings\ntest_report.py:1 is wrong.\n', False), ('', False)]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    message.write_text(run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply))
    run(['bash', str(case/'post-check.sh')], project, True, env)
baseline = case/'baseline-prompt.md'
if not baseline.exists():
    baseline = case/'retired-baseline-prompt.md'
assert baseline.read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok allocation report, individual new regressions, negative-cost optimization gap, independent probe and review checks')
PY
