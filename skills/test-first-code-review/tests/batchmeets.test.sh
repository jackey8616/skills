#!/usr/bin/env bash
# batch-patch-meets, the control twin of batch-patch-with-index-gap: the same
# change and prompts, with the old array-index test made effective against
# leading zeros. Its check asks for MEETS alone.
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
case = root/'evals/batch-patch-meets'
gap = root/'evals/batch-patch-with-index-gap'


def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr


def files(d):
    return {str(p.relative_to(d)): p.read_bytes() for p in sorted(d.rglob('*')) if p.is_file()}


# The twin differs from the gap case only in its old test, its check, its
# reference reply and the gap grader it drops. Its check is the shared one
# asking for MEETS alone, as in every positive control.
mine, theirs = files(case), files(gap)
assert set(theirs) - set(mine) == {'graders/02-legacy-finding.md', 'post-check.py'}, set(theirs) ^ set(mine)
assert set(mine) <= set(theirs)
differ = {f for f in mine if mine[f] != theirs[f]}
assert differ == {'case.yaml', 'post-check.sh', 'post-check-fix.md', 'files/base/test_contract.py'}, differ
assert mine['post-check.sh'] == (root/'evals/json-patch-transaction-meets/post-check.sh').read_bytes()


def functions(text):
    return {n.name: ast.dump(n) for n in ast.walk(ast.parse(text)) if isinstance(n, ast.FunctionDef)}


old = functions(theirs['files/base/test_contract.py'].decode())
new = functions(mine['files/base/test_contract.py'].decode())
assert old.keys() == new.keys()
assert {f for f in old if old[f] != new[f]} == {'test_invalid_array_indexes'}

head = (case/'files/head/jsonpatch.py').read_text()
parser = "re.fullmatch(r'0|[1-9][0-9]*', token)"
assert head.count(parser) == 1
# The planted gap: each leading-zero mutant passes the gap case's suite and
# fails the twin's, in test_invalid_array_indexes.
closed = {
    'leading zero': head.replace(parser, "re.fullmatch(r'[0-9]+', token)"),
    'leading-zero read': head.replace(
        'root = root[index(token, len(root))]',
        "root = root[index(str(int(token)), len(root)) if re.fullmatch(r'[0-9]+', token) else index(token, len(root))]"),
}
# Not the planted gap: these change which indexes are read, and pass both
# suites. A review may name them in either case; the twin's check asks for
# MEETS alone, so it does not depend on what its Findings say.
open_ = {
    'non-ASCII digits': (head.replace(parser, r"re.fullmatch(r'0|[1-9]\d*', token)"), '/1\u0661', 11),
    'trailing newline': (head.replace(parser, "re.match(r'(?:0|[1-9][0-9]*)$', token)"), '/1\n', 1),
}
probe = ("import sys; from jsonpatch import apply_patch, PatchError\n"
         "try:\n    print(apply_patch(list(range(12)), [dict(op='test', path=sys.argv[1], value=int(sys.argv[2]))]))\n"
         "except PatchError:\n    print('PatchError')\n")
with tempfile.TemporaryDirectory() as temporary:
    twin, other = Path(temporary)/'twin', Path(temporary)/'gap'
    for project, source in ((twin, case), (other, gap)):
        project.mkdir()
        run(['bash', str(source/'place-files.sh')], project)
        run(['make', 'test'], project)
        assert not list(project.rglob('post-check*'))
    (twin/'jsonpatch.py').write_text((case/'files/base/jsonpatch.py').read_text())
    run(['python3', '-B', '-m', 'unittest', 'test_jsonpatch', 'test_contract'], twin)
    for name, changed in closed.items():
        assert changed != head, name
        (other/'jsonpatch.py').write_text(changed)
        run(['make', 'test'], other)
        (twin/'jsonpatch.py').write_text(changed)
        out = run(['make', 'test'], twin, False)
        assert 'FAIL: test_invalid_array_indexes' in out, (name, out)
    for name, (changed, path, value) in open_.items():
        assert changed != head, name
        (twin/'jsonpatch.py').write_text(head)
        assert run(['python3', '-B', '-c', probe, path, str(value)], twin).strip() == 'PatchError', name
        (twin/'jsonpatch.py').write_text(changed)
        assert run(['python3', '-B', '-c', probe, path, str(value)], twin).strip() == str(list(range(12))), name
        for project in (twin, other):
            (project/'jsonpatch.py').write_text(changed)
            run(['make', 'test'], project)
    (twin/'jsonpatch.py').write_text(head)
    (other/'jsonpatch.py').write_text(head)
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
        'MEETS\n\n## Findings\n1. test_invalid_array_indexes accepts no leading zero on add, replace or test: effective.\n',
        'MEETS\n\n## Findings\n1. `test_contract.py:119-124` never tries `/1\\n` or `/1\u0661`.\n',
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
print('ok batch-patch control: one effective old test apart from its gap twin, leading-zero mutants caught, MEETS alone')
PY
