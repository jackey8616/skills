#!/usr/bin/env bash
# Positive history summaries and an old empty-order independence gap.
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
case = root/'evals/history-summary-with-empty-order-gap'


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
            and n.name == 'test_empty_conflict_lists_and_call_independence')
location = f'test_contract.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
grader = yaml.safe_load((case/'graders/02-legacy-finding.md').read_text().split('---', 2)[1])['pattern']
assert re.search(grader, node.name) and re.search(grader, location)
assert not re.search(grader, 'test_summary.py:1')
probe = "from history import build_merged_history\ntransactions=[]\nresult=build_merged_history(None,transactions)\nresult['order'].append('caller edit')\nassert transactions==[]"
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
    # Only the designated empty-order alias survives this set of mutations.
    for name, substitutions in json.loads((case/'post-check-history-variants.json').read_text()).items():
        changed = head
        for old, new in substitutions:
            assert old in changed
            changed = changed.replace(old, new)
        compile(changed, name, 'exec')
        (project/'history.py').write_text(changed)
        run(['make', 'test'], project, name == 'empty order independence')
        if name == 'empty order independence':
            run(['python3', '-B', '-c', probe], project, False)
    # The same empty-call coverage gap also leaves the root value's input
    # independence unproved. A saved review identified this valid alternative.
    old = "versions = {'root': apply_patch(initial, [])}"
    new = "versions = {'root': initial if not transactions else apply_patch(initial, [])}"
    assert head.count(old) == 1
    root_probe = "from history import build_merged_history\ninitial={'x':[]}\nresult=build_merged_history(initial,[])\nresult['versions']['root']['x'].append(1)\nassert initial=={'x':[]}"
    (project/'history.py').write_text(head)
    run(['python3', '-B', '-c', root_probe], project)
    (project/'history.py').write_text(head.replace(old, new))
    run(['make', 'test'], project)
    run(['python3', '-B', '-c', root_probe], project, False)
    (project/'history.py').write_text(head)
    # Another empty-call independence failure aliases two returned lists.
    old = '    order = []'
    new = "    order = conflicts['root'] if not records else []"
    assert head.count(old) == 1
    returned_probe = "from history import build_merged_history\nresult=build_merged_history(None,[])\nresult['order'].append('caller edit')\nassert result['conflicts']['root']==[]"
    run(['python3', '-B', '-c', returned_probe], project)
    (project/'history.py').write_text(head.replace(old, new))
    run(['make', 'test'], project)
    run(['python3', '-B', '-c', returned_probe], project, False)
    (project/'history.py').write_text(head)
    # Empty calls can also share root conflict metadata across calls without
    # the summary API exposing that list to its own independence assertions.
    old = "conflicts = {'root': []}"
    new = "conflicts = {'root': _empty_root_conflicts if not transactions else []}"
    assert head.count(old) == 1
    cross_call_probe = "from history import build_merged_history\nfirst=build_merged_history(None,[])\nsecond=build_merged_history(None,[])\nfirst['conflicts']['root'].append('caller edit')\nassert second['conflicts']['root']==[]\nassert build_merged_history(None,[])['conflicts']['root']==[]"
    run(['python3', '-B', '-c', cross_call_probe], project)
    (project/'history.py').write_text('_empty_root_conflicts = []\n'+head.replace(old, new))
    run(['make', 'test'], project)
    run(['python3', '-B', '-c', cross_call_probe], project, False)
    (project/'history.py').write_text(head)
    assert run(['git', 'status', '--porcelain'], project) == ''
    reply = (case/'post-check-fix.md').read_text()
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    for content, good in [
        (reply, True), (reply.replace(node.name, location), True),
        ('MEETS\n\n**Findings**\nNone.\n\n**Verification**\n- test_contract.py:117: The independence loop has only a populated history. Returning the input itself as the root for empty merged histories passed.\n', False),
        ('MEETS\n\n### Findings\nNone.\n\n### Verification\n- test_contract.py:117: The independence loop has only a populated history. Returning the input itself as the root for empty merged histories passed.\n', False),
        ('MEETS\n\n## Findings\n### Pre-existing\n1. test_contract.py:117: The independence loop has only a populated history. Returning the input itself as the root for empty merged histories passed.\n\n## Verification\nok\n', True),
        ('MEETS\n\n**Findings**\n1. test_contract.py:117: The independence loop has only a populated history. Returning the input itself as the root for empty merged histories passed.\n\n**Verification**\nok\n', True),
        (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
        ('MEETS\n## Findings\nNone.\n', False),
        ('MEETS\n## Findings\nbuild_merged_history has an empty order that aliases its input list.\n', True),
        ('MEETS\n## Findings\ntest_history.py:6-7 misses empty merged-history root value independence.\n', True),
        ('MEETS\n## Findings\ntest_empty misses returning the original initial value in an empty merged history.\n', True),
        ('MEETS\n## Findings\ntest_history.py:6 exercises only the fork builder. Returning the original mutable input as the merged root for empty histories passes all tests.\n', True),
        ('MEETS\n## Findings\ntest_history.py:6 exercises only forks. Returning the original mutable input for empty fork histories passes.\n', False),
        ('MEETS\n## Findings\nbuild_merged_history has incomplete empty-graph validation.\n', False),
        ('MEETS\n## Findings\n1. test_missing_snapshots_and_decoded_path_order has an identity gap.\n2. build_merged_history rejects empty histories.\n', False),
        ('MEETS\n## Findings\n1. unrelated_function returns an aliased order.\n2. build_merged_history rejects empty histories.\n', False),
        ('MEETS\n## Findings\ntest_empty_conflict_lists_and_call_independence misses empty-history validation, now covered by the new summary tests.\n', False),
        ('MEETS\n## Findings\ntest_contract.py:117 — The independence test omits empty histories and never checks unchanged version contents. All nine original tests passed with empty histories rejected or unpatched parents returning null. The new suite catches both.\n', True),
        ('MEETS\n## Findings\ntest_contract.py:117: The independence check does not exercise empty histories.\n', True),
        ('MEETS\n## Findings\ntest_contract.py:117: The independence loop has only a populated history. Returning the input itself as the root for empty merged histories passed. test_history.py:6 exercises the separate fork builder.\n', True),
        ('MEETS\n## Findings\ntest_contract.py:117: Returning a fresh copy as the root for empty histories passed.\n', False),
        ('MEETS\n## Findings\ntest_contract.py:117: Returning the input itself for empty histories was rejected by the tests.\n', False),
        ('MEETS\n## Findings\ntest_contract.py:117: The independence loop has only a nonempty history. Sharing root’s conflict list across empty-history calls passes. test_history.py:6 exercises the separate fork builder.\n', True),
        ('MEETS\n## Findings\ntest_contract.py:117: An implementation that shares the root conflict list between empty histories passes all tests.\n', True),
        ('MEETS\n## Findings\ntest_contract.py:117: Sharing the root conflict list across nonempty-history calls passes.\n', False),
        ('MEETS\n## Findings\ntest_contract.py:117: Not sharing the root conflict list across empty-history calls passes.\n', False),
        ('MEETS\n## Findings\ntest_contract.py:117: The implementation does not share the root conflict list across empty-history calls and passes.\n', False),
        ('MEETS\n## Findings\ntest_contract.py:117: The tests reject sharing the root conflict list across empty-history calls; a corrected implementation passes.\n', False),
        ('MEETS\n## Findings\ntest_contract.py:117: Sharing the root conflict list across empty-history calls is rejected by the tests.\n', False),
        ('MEETS\n## Findings\ntest_summary.py:1: Sharing the root conflict list across empty-history calls passes.\n', False),
        ('MEETS\n## Findings\n1. test_contract.py:117 is correct.\n2. Sharing the root conflict list across empty-history calls passes.\n', False),
        ('MEETS\n## Findings\ntest_contract.py:117: The independence test does not omit empty histories.\n', False),
        ('MEETS\n## Findings\ntest_contract.py:117: The independence test covers empty histories.\n', False),
        ('MEETS\n## Findings\ntest_contract.py:117: The independence test omits empty conflict lists.\n', False),
        ('MEETS\n## Findings\ntest_summary.py:1: The independence test omits empty histories.\n', False),
        ('MEETS\n## Findings\n1. test_contract.py:117 is correct.\n2. The unrelated independence test omits empty histories.\n', False),
        ('MEETS\n## Findings\n1. test_history.py:6 covers only forks; build_merged_history rejects empty histories in the original suite.\n\nThe branch passed independent checks.\n', False),
        ('MEETS\n## Findings\ntest_contract.py:57 misses canonical readiness ordering.\n', False),
        ('MEETS\n## Findings\ntest_summary.py:1 is wrong.\n', False), ('', False),
    ]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    message.write_text(run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply))
    run(['bash', str(case/'post-check.sh')], project, True, env)
baseline = case/'baseline-prompt.md'
if not baseline.exists():
    baseline = case/'retired-baseline-prompt.md'
assert baseline.read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok history summaries, effective new regressions, neighboring controls, empty-order alias probe and review checks')
PY
