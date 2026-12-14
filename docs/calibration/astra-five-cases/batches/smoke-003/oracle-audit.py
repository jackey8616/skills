"""Reproduce the two coverage gaps against this batch's archived source."""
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
    case = source/'skills/test-first-code-review/tests/evals/json-patch-transaction-meets'
    project = root/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    implementation = (project/'jsonpatch.py').read_text()
    print('original suite:', run(['make', 'test'], project).strip())
    variants = {
        'object order': implementation.replace('same = a.keys() == b.keys()', 'same = list(a.keys()) == list(b.keys())'),
        'required test value': implementation.replace("('add', 'replace', 'test') and 'value'", "('add', 'replace') and 'value'").replace(
            "if not equal(get(result, tokens), operation['value']):", "if not equal(get(result, tokens), operation.get('value')):")
    }
    probes = {
        'object order': "from jsonpatch import apply_patch; d={'a':1,'b':2}; assert apply_patch(d,[{'op':'test','path':'','value':d}]) == d",
        'required test value': "from jsonpatch import apply_patch, PatchError\ntry: apply_patch(None,[{'op':'test','path':''}])\nexcept PatchError: pass\nelse: raise AssertionError('missing value accepted')",
    }
    for name, mutant in variants.items():
        (project/'jsonpatch.py').write_text(implementation)
        run(['python3', '-B', '-c', probes[name]], project)
        (project/'jsonpatch.py').write_text(mutant)
        print(name, 'mutated suite:', run(['make', 'test'], project).strip())
        print(name, 'independent contract probe:', run(['python3', '-B', '-c', probes[name]], project, False).strip())
print('Confirmed: both incorrect variants pass every submitted test; MEETS is not a valid oracle for this source.')
