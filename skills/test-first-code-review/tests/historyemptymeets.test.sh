#!/usr/bin/env bash
# history-summary-empty-order-meets, the control twin of history-summary-with-empty-order-gap:
# the same change and prompts, with the old independence test running an
# empty history again. Its check asks for MEETS alone.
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
case = root/'evals/history-summary-empty-order-meets'
gap = root/'evals/history-summary-with-empty-order-gap'


def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr


def files(d):
    return {str(p.relative_to(d)): p.read_bytes() for p in sorted(d.rglob('*')) if p.is_file()}


# The twin differs from the gap case only in one line of its old test, its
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
old_lines = theirs['files/base/test_contract.py'].decode().splitlines()
new_lines = mine['files/base/test_contract.py'].decode().splitlines()
assert len(old_lines) == len(new_lines)
changed = [(a, b) for a, b in zip(old_lines, new_lines) if a != b]
assert changed == [("        for transactions in ([patch('a'), patch('b', 'a'), merge('c', 'a', 'a', 'a')],):",
                    "        for transactions in ([], [patch('a'), patch('b', 'a'), merge('c', 'a', 'a', 'a')]):")], changed
tree = ast.parse(mine['files/base/test_contract.py'].decode())
node = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
            and n.name == 'test_empty_conflict_lists_and_call_independence')
assert node.lineno <= new_lines.index(changed[0][1]) + 1 <= node.end_lineno

head = (case/'files/head/history.py').read_text()
variants = json.loads((gap/'post-check-history-variants.json').read_text())
alternatives = [
    ("versions = {'root': apply_patch(initial, [])}",
     "versions = {'root': initial if not transactions else apply_patch(initial, [])}", ''),
    ('    order = []', "    order = conflicts['root'] if not records else []", ''),
    ("conflicts = {'root': []}", "conflicts = {'root': _empty_root_conflicts if not transactions else []}",
     '_empty_root_conflicts = []\n'),
]
mutants = {}
for name, substitutions in variants.items():
    text = head
    for old, new in substitutions:
        assert old in text
        text = text.replace(old, new)
    mutants[name] = text
for old, new, prefix in alternatives:
    assert head.count(old) == 1
    mutants[old.strip()] = prefix + head.replace(old, new)
# The four that survive the gap case's suite are the empty-history ones.
surviving = {'empty order independence', *(old.strip() for old, _, _ in alternatives)}
with tempfile.TemporaryDirectory() as temporary:
    twin, other = Path(temporary)/'twin', Path(temporary)/'gap'
    for project, source in ((twin, case), (other, gap)):
        project.mkdir()
        run(['bash', str(source/'place-files.sh')], project)
        run(['make', 'test'], project)
        assert not list(project.rglob('post-check*'))
    (twin/'history.py').write_text((case/'files/base/history.py').read_text())
    run(['python3', '-B', '-m', 'unittest', 'test_history', 'test_contract'], twin)
    for name, text in mutants.items():
        compile(text, name, 'exec')
        (other/'history.py').write_text(text)
        run(['make', 'test'], other, name in surviving)
        (twin/'history.py').write_text(text)
        out = run(['make', 'test'], twin, False)
        if name in surviving:
            assert 'FAIL: test_empty_conflict_lists_and_call_independence' in out, (name, out)
    (twin/'history.py').write_text(head)
    (other/'history.py').write_text(head)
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
        'MEETS\n\n## Findings\n1. test_contract.py:117: The independence test covers empty histories, so aliasing fails it.\n',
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
print('ok history-summary empty-order control: one line apart from its gap twin, empty-history mutants caught, MEETS alone')
PY
