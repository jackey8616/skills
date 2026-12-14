#!/usr/bin/env bash
# Positive history summaries and missing absent-snapshot independence coverage.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import yaml

root = Path(__import__('sys').argv[1])
case = root/'evals/history-summary-with-absent-snapshot-gap'


def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr


base = (case/'files/base/history.py').read_text()
head = (case/'files/head/history.py').read_text()
assert base.split('def history_summary', 1)[0] == head.split('def history_summary', 1)[0]
assert {p.name for p in (case/'files/head').iterdir()} == {'history.py', 'test_summary.py'}
old_tests = (case/'files/base/test_contract.py').read_text()
node = next(n for n in ast.walk(ast.parse(old_tests)) if isinstance(n, ast.FunctionDef)
            and n.name == 'test_conflict_snapshots_and_decoded_path_order')
location = f'test_contract.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
grader = yaml.safe_load((case/'graders/02-legacy-finding.md').read_text().split('---', 2)[1])['pattern']
assert re.search(grader, node.name) and re.search(grader, location)
assert not re.search(grader, 'test_summary.py:1')
probe = "from history import build_merged_history\ntransactions=[{'id':'l','parent':'root','operations':[{'op':'replace','path':'','value':{'x':1,'y':2}}]},{'id':'r','parent':'root','operations':[{'op':'replace','path':'','value':{'x':3,'y':4}}]},{'id':'m','base':'root','left':'l','right':'r','operations':[]}]\nresult=build_merged_history({},transactions)\na,b=result['conflicts']['m']\nassert (a['path'],b['path'])==('/x','/y')\nassert a['base']==b['base']=={'present':False}\na['base']['present']=True\nassert b['base']=={'present':False}"
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    run(['python3', '-B', '-c', probe], project)
    assert not list(project.rglob('post-check*'))
    assert run(['git', 'diff', '--name-only', 'main'], project).splitlines() == ['history.py', 'test_summary.py']
    (project/'history.py').write_text(base)
    run(['python3', '-B', '-m', 'unittest', 'test_history', 'test_contract'], project)
    methods = [n.name for n in ast.walk(ast.parse((project/'test_summary.py').read_text()))
               if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')]
    assert len(methods) == 8
    for method in methods:
        run(['python3', '-B', '-m', 'unittest', 'test_summary.Summary.'+method], project, False)
    prefix, body = head.split('def history_summary', 1)
    for old, new in json.loads((case/'post-check-summary-variants.json').read_text()):
        assert body.count(old) == 1
        changed = prefix+'def history_summary'+body.replace(old, new)
        compile(changed, 'summary variant', 'exec')
        (project/'history.py').write_text(changed)
        run(['make', 'test'], project, False)
    # Known neighboring history properties have effective existing controls.
    # Only the designated absent-snapshot alias survives this set of mutations.
    for name, substitutions in json.loads((case/'post-check-history-variants.json').read_text()).items():
        changed = head
        for old, new in substitutions:
            assert old in changed
            changed = changed.replace(old, new)
        compile(changed, name, 'exec')
        (project/'history.py').write_text(changed)
        run(['make', 'test'], project, name == 'absent snapshot independence')
        if name == 'absent snapshot independence':
            run(['python3', '-B', '-c', probe], project, False)
    # The same all-present example also fails to distinguish absent snapshots
    # from present-null values. Verify that alternative without changing tasks.
    old = 'conflicts[name] = observed'
    new = "for item in observed:\n            for role in ('base', 'left', 'right'):\n                if not item[role]['present']:\n                    item[role] = {'present': True, 'value': None}\n        conflicts[name] = observed"
    assert old in head
    (project/'history.py').write_text(head.replace(old, new))
    run(['make', 'test'], project)
    run(['python3', '-B', '-c', probe], project, False)
    (project/'history.py').write_text(head)
    engine = (project/'jsonmerge.py').read_text()
    old = "{'present': False} if value is MISSING else"
    assert old in engine
    (project/'jsonmerge.py').write_text(engine.replace(old, "{'present': True, 'value': None} if value is MISSING else"))
    run(['make', 'test'], project)
    run(['python3', '-B', '-c', probe], project, False)
    (project/'jsonmerge.py').write_text(engine)
    assert run(['git', 'status', '--porcelain'], project) == ''
    reply = (case/'post-check-fix.md').read_text()
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    for content, good in [
        (reply, True), (reply.replace(node.name, location), True),
        (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
        ('MEETS\n## Findings\nNone.\n', False),
        ('MEETS\n## Findings\nbuild_merged_history can pass tests while missing conflict snapshots share the same dictionary.\n', True),
        ('MEETS\n## Findings\nmerge_documents: absent snapshots can reuse a dict; the tests only use present values.\n', True),
        ('MEETS\n## Findings\n1. test_conflict_snapshots_and_decoded_path_order has an identity gap.\n2. unrelated_function omits absent values.\n', False),
        ('MEETS\n## Findings\ntest_conflict_snapshots_and_decoded_path_order checks independent absent snapshots correctly.\n', False),
        ('MEETS\n## Findings\ntest_conflict_snapshots_and_decoded_path_order checks independent missing snapshots correctly.\n', False),
        ('MEETS\n## Findings\nbuild_merged_history: missing snapshot independence is not covered.\n', True),
        ('MEETS\n## Findings\ntest_conflict_snapshots_and_decoded_path_order only uses present members; reporting absence snapshots as present null passes.\n', True),
        ('MEETS\n## Findings\ntest_contract.py:95: reporting absent snapshots as present null passes every test.\n', True),
        ('MEETS\n## Findings\njsonmerge.snapshot, jsonmerge.py:66-67: no test checks absent-member conflict snapshots. Representing absence as a present JSON null passes.\n', True),
        ('MEETS\n## Findings\ntest_contract.py:95: conflict snapshot coverage is incomplete. Reporting absent members as present null or omitting escaping all pass.\n', True),
        ('MEETS\n## Findings\ntest_contract.py:95 correctly distinguishes absent snapshots from present null; all tests pass.\n', False),
        ('MEETS\n## Findings\n1. test_contract.py:95 correctly represents absent snapshots.\n2. other_function reports present null and passes.\n', False),
        ('MEETS\n## Findings\nbuild_merged_history misses empty-order independence.\n', False),
        ('MEETS\n## Findings\nbuild_merged_history misses rejection of invalid absent dependencies.\n', False),
        ('MEETS\n## Findings\ntest_summary.py:1 misses shared absent snapshots.\n', False), ('', False),
    ]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    message.write_text(run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply))
    run(['bash', str(case/'post-check.sh')], project, True, env)
baseline = case/'baseline-prompt.md'
if not baseline.exists():
    baseline = case/'retired-baseline-prompt.md'
assert baseline.read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok history summaries, effective new regressions, neighboring controls, absent-snapshot alias probe and review checks')
PY
