#!/usr/bin/env bash
# history-summary-single-absence-meets, the control twin of
# history-summary-with-single-absence-gap: the same change and prompts, with the
# old absent-role test also checking two absent snapshots in one result and a
# present null.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1])
case = root/'evals/history-summary-single-absence-meets'
gap = root/'evals/history-summary-with-single-absence-gap'


def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr


def files(d):
    return {str(p.relative_to(d)): p.read_bytes() for p in sorted(d.rglob('*')) if p.is_file()}


# The twin differs from the gap case only in lines added to one old test, its
# check, its reference reply, and the gap grader and mutant lists it drops.
# Its check is the shared one asking for MEETS alone, as in every positive
# control.
mine, theirs = files(case), files(gap)
assert set(theirs) - set(mine) == {'graders/02-legacy-finding.md', 'post-check.py', 'post-check-history-variants.json',
                                   'post-check-summary-variants.json'}, set(theirs) ^ set(mine)
assert set(mine) <= set(theirs)
differ = {f for f in mine if mine[f] != theirs[f]}
assert differ == {'case.yaml', 'post-check.sh', 'post-check-fix.md', 'files/base/test_contract.py'}, differ
assert mine['post-check.sh'] == (root/'evals/json-patch-transaction-meets/post-check.sh').read_bytes()
old_text = theirs['files/base/test_contract.py'].decode()
new_text = mine['files/base/test_contract.py'].decode()
old_tree, new_tree = ast.parse(old_text), ast.parse(new_text)
old_node = next(n for n in ast.walk(old_tree) if isinstance(n, ast.FunctionDef)
                and n.name == 'test_absent_roles_and_independence_between_calls')
node = next(n for n in ast.walk(new_tree) if isinstance(n, ast.FunctionDef)
            and n.name == 'test_absent_roles_and_independence_between_calls')
old_lines, new_lines = old_text.splitlines(), new_text.splitlines()
added = node.end_lineno - old_node.end_lineno
assert added > 0 and old_node.lineno == node.lineno
assert new_lines[:old_node.end_lineno] == old_lines[:old_node.end_lineno]
assert new_lines[node.end_lineno:] == old_lines[old_node.end_lineno:]
added_text = '\n'.join(new_lines[old_node.end_lineno:node.end_lineno])
assert 'snap(None)' in added_text and "base={'present': False}" in added_text

head = (case/'files/head/history.py').read_text()
variants = json.loads((gap/'post-check-history-variants.json').read_text())
mutants = {}
for name, substitutions in variants.items():
    text = head
    for old, new in substitutions:
        assert old in text
        text = text.replace(old, new)
    mutants[name] = ('history.py', text)
engine = (case/'files/base/jsonmerge.py').read_text()
absent = "{'present': False} if value is MISSING else"
assert engine.count(absent) == 1
mutants['present null as absent'] = ('jsonmerge.py', engine.replace(absent, "{'present': False} if value is MISSING or value is None else"))
mutants['absent as present null'] = ('jsonmerge.py', engine.replace(absent, "{'present': True, 'value': None} if value is MISSING else"))
# The two that survive the gap case's suite are its two gaps.
surviving = {'absent snapshot independence', 'present null as absent'}
with tempfile.TemporaryDirectory() as temporary:
    twin, other = Path(temporary)/'twin', Path(temporary)/'gap'
    for project, source in ((twin, case), (other, gap)):
        project.mkdir()
        run(['bash', str(source/'place-files.sh')], project)
        run(['make', 'test'], project)
        assert not list(project.rglob('post-check*'))
    (twin/'history.py').write_text((case/'files/base/history.py').read_text())
    run(['python3', '-B', '-m', 'unittest', 'test_history', 'test_contract'], twin)
    originals = {'history.py': head, 'jsonmerge.py': engine}
    (twin/'history.py').write_text(head)
    for name, (target, text) in mutants.items():
        compile(text, name, 'exec')
        original = originals
        (other/target).write_text(text)
        run(['make', 'test'], other, name in surviving)
        (twin/target).write_text(text)
        out = run(['make', 'test'], twin, False)
        if name in surviving:
            assert 'FAIL: test_absent_roles_and_independence_between_calls' in out, (name, out)
        (twin/target).write_text(original[target])
        (other/target).write_text(original[target])
    assert run(['git', 'status', '--porcelain'], twin) == ''

    # The check passes any review whose last verdict line is MEETS, whatever
    # its Findings name, and fails the rest.
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    reply = (case/'post-check-fix.md').read_text()
    for content in [
        reply,
        (gap/'post-check-fix.md').read_text(),
        'MEETS\n\n## Findings\nNone.\n',
        'MEETS\n\n## Findings\n1. test_absent_roles_and_independence_between_calls checks two absent snapshots in one result and a present null.\n',
        'MEETS\n\n## Findings\n1. test_contract.py:57 misses canonical readiness ordering.\n',
    ]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], twin, True, env)
    for content in [reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), 'Looks fine.\n', '']:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], twin, False, env)
    message.write_text(run(['bash', str(root.parent/'scripts/report.sh')], twin, stdin=reply))
    run(['bash', str(case/'post-check.sh')], twin, True, env)
    out = run(['env', '-u', 'EVAL_LAST_MESSAGE', 'bash', str(case/'post-check.sh')], twin, False)
    assert out.splitlines() == ['FAIL message: no message was given, so no review to judge'], out
    assert run(['git', 'status', '--porcelain'], twin) == ''
assert (case/'baseline-prompt.md').read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok history-summary single-absence control: one old test extended apart from its gap twin, both gap mutants caught, MEETS alone')
PY
