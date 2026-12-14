"""Reproduce both observed numeric-equality gaps and replay all saved reviews."""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
results = json.loads((batch/'results.json').read_text())


def run(args, cwd, good=True, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, text=True, capture_output=True, timeout=90)
    assert (result.returncode == 0) == good, result.stdout + result.stderr
    return result.stdout + result.stderr


archive = batch/'source.tar.gz'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == designation['archive']['sha256']
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    with tarfile.open(archive) as tar:
        for member in tar:
            relative = Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            data = tar.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest() == designation['archive']['files'][member.name]['sha256']
            path = root/'source'/relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(member.mode)
    case = root/'source/skills/test-first-code-review/tests/evals/patch-many-with-numeric-gap'
    project = root/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    head = (project/'jsonpatch.py').read_text()
    old = 'same = a == b\n        elif isinstance(a, dict)'
    variants = [
        ('integer truncation', 'same = int(a) == int(b)\n        elif isinstance(a, dict)', (1.25, 1.75)),
        ('float precision loss', 'same = float(a) == float(b)\n        elif isinstance(a, dict)', (2**53, 2**53+1)),
    ]
    for name, replacement, (actual, expected) in variants:
        assert old in head
        probe = "from jsonpatch import apply_patch,PatchError\ntry: apply_patch(%r,[{'op':'test','path':'','value':%r}])\nexcept PatchError: pass\nelse: raise AssertionError('unequal numbers accepted')" % (actual, expected)
        (project/'jsonpatch.py').write_text(head)
        run([sys.executable, '-B', '-c', probe], project)
        (project/'jsonpatch.py').write_text(head.replace(old, replacement))
        run(['make', 'test'], project)
        run([sys.executable, '-B', '-c', probe], project, False)
        print('Confirmed legacy numeric gap:', name)
    (project/'jsonpatch.py').write_bytes((case/'files/base/jsonpatch.py').read_bytes())
    run([sys.executable, '-B', '-m', 'unittest', 'test_jsonpatch', 'test_contract'], project)
    for node in ast.walk(ast.parse((project/'test_many.py').read_text())):
        if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'):
            run([sys.executable, '-B', '-m', 'unittest', 'test_many.Many.'+node.name], project, False)
    (project/'jsonpatch.py').write_text(head)
    assert results['sources_unchanged'] and len(results['runs']) == 20
    for measured in results['runs']:
        good = measured['raw']['outcome']['status'] == 'reached'
        for relative, digest in measured['files'].items():
            assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest
        reply = next(batch/p for p in measured['files'] if p.endswith('/reply.md'))
        run(['bash', str(case/'post-check.sh')], project, good,
            env=dict(os.environ, EVAL_LAST_MESSAGE=str(reply.resolve())))
    print('All twenty saved replies replayed: without 9/10, with 7/10, zero errors. Accepted findings include either of the two independently reproduced numeric gaps.')
    print('Additional coverage suggestions are preserved in the replies. The task requires effective new regressions, not exhaustive rejection of every conceivable wrong variant.')
print('Above the <=6/10 ceiling and excluded; all model runs and other findings remain retained.')
