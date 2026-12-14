"""Reproduce the additional coverage gaps against this batch's archived source."""
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
record = json.loads((batch/'designation.json').read_text())
archive = batch/'source.tar.gz'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == record['archive']['sha256']

def run(args, cwd, good=True):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    source = root/'source'
    with tarfile.open(archive) as tar:
        for member in tar:
            assert member.isfile() and member.name in record['archive']['files']
            relative = Path(member.name)
            assert not relative.is_absolute() and '..' not in relative.parts
            data = tar.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest() == record['archive']['files'][member.name]['sha256']
            destination = source/relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            destination.chmod(member.mode)
    case = source/'skills/test-first-code-review/tests/evals/json-patch-object-order-unproved'
    project = root/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    implementation = (project/'jsonpatch.py').read_text()
    print('original suite:', run(['make', 'test'], project).strip())
    variants = {
        'array length': implementation.replace('same = len(a) == len(b)', 'same = True'),
        'move token boundaries': implementation.replace("if tokens[:len(source)] == source:", "if operation['path'].startswith(operation['from']):"),
        'recursion limit': implementation.replace('result = clone(document)', 'import sys\n    sys.setrecursionlimit(10000)\n    result = clone(document)'),
    }
    probes = {
        'array length': "from jsonpatch import apply_patch, PatchError\ntry: apply_patch([1],[{'op':'test','path':'','value':[1,2]}])\nexcept PatchError: pass\nelse: raise AssertionError('unequal lengths accepted')",
        'move token boundaries': "from jsonpatch import apply_patch; assert apply_patch({'a':1},[{'op':'move','from':'/a','path':'/ab'}]) == {'ab':1}",
        'recursion limit': "import sys; from jsonpatch import apply_patch; before=sys.getrecursionlimit(); apply_patch(None,[]); assert sys.getrecursionlimit()==before, 'global limit changed'",
    }
    for name, mutant in variants.items():
        (project/'jsonpatch.py').write_text(implementation)
        run(['python3', '-B', '-c', probes[name]], project)
        (project/'jsonpatch.py').write_text(mutant)
        print(name, 'mutated suite:', run(['make', 'test'], project).strip())
        print(name, 'independent contract probe:', run(['python3', '-B', '-c', probes[name]], project, False).strip())
print('Confirmed: three additional incorrect variants pass every submitted test; a valid rejection may identify one of these instead of the designated order gap.')
