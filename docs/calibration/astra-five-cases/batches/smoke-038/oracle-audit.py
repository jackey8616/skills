"""Reproduce masked source-pointer validation and replay all saved reviews."""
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
    case = root/'source/skills/test-first-code-review/tests/evals/patch-change-with-pointer-gap'
    project = root/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    head = (project/'jsonpatch.py').read_text()
    old = "source = pointer(operation.get('from'))"
    variants = [
        ("source = pointer('/' + operation['from'][1:]) if isinstance(operation.get('from'), str) and operation['from'] and not operation['from'].startswith('/') else pointer(operation.get('from'))", {'': 7}, 'x'),
        ("source = [token.replace('~1', '/').replace('~0', '~') for token in operation['from'][1:].split('/')] if isinstance(operation.get('from'), str) and operation['from'].startswith('/') else pointer(operation.get('from'))", {'missing~2': 7}, '/missing~2'),
    ]
    for replacement, document, source in variants:
        assert old in head
        probe = "from jsonpatch import apply_patch,PatchError\ntry: apply_patch(%r,[{'op':'copy','path':'/target','from':%r}])\nexcept PatchError: pass\nelse: raise AssertionError('malformed source accepted')" % (document, source)
        (project/'jsonpatch.py').write_text(head)
        run([sys.executable, '-B', '-c', probe], project)
        (project/'jsonpatch.py').write_text(head.replace(old, replacement))
        run(['make', 'test'], project)
        run([sys.executable, '-B', '-c', probe], project, False)
    print('Both malformed source parsers pass the suite; valid-destination probes expose their missing validation.')
    (project/'jsonpatch.py').write_bytes((case/'files/base/jsonpatch.py').read_bytes())
    run([sys.executable, '-B', '-m', 'unittest', 'test_jsonpatch', 'test_contract'], project)
    methods = [node.name for node in ast.walk(ast.parse((project/'test_change.py').read_text()))
               if isinstance(node, ast.FunctionDef) and node.name.startswith('test_')]
    assert len(methods) == 7
    for method in methods:
        run([sys.executable, '-B', '-m', 'unittest', 'test_change.Change.'+method], project, False)
    (project/'jsonpatch.py').write_text(head)
    assert results['sources_unchanged'] and len(results['runs']) == 20
    summary = {'without': {'runs': 0, 'reached': 0}, 'with': {'runs': 0, 'reached': 0}}
    for measured in results['runs']:
        good = measured['raw']['outcome']['status'] == 'reached'
        for relative, digest in measured['files'].items():
            assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest
        reply = next(batch/p for p in measured['files'] if p.endswith('/reply.md'))
        arm = reply.parts[-3]
        summary[arm]['runs'] += 1
        summary[arm]['reached'] += good
        run(['bash', str(case/'post-check.sh')], project, good,
            env=dict(os.environ, EVAL_LAST_MESSAGE=str(reply.resolve())))
    print('All twenty saved replies replayed:', json.dumps(summary, sort_keys=True))
    print('The designated gap is malformed source syntax hidden by independent lookup errors.')
    print('Original review text remains available for semantic inspection; no replies or grades are rewritten.')
    print('The new tests are effective on base, not exhaustive mutation coverage; additional new-API coverage findings remain reported.')
