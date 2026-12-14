"""Check the positive JSON Patch control for independently reproduced coverage gaps."""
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
    run(['make', 'test'], project)
    implementation = (project/'jsonpatch.py').read_text()
    additional = {
        'boolean equality': implementation.replace('type(a) is type(b) and a == b', 'type(a) is type(b)'),
        'test reads original document': implementation.replace('get(result, tokens)', 'get(document, tokens)'),
        'copy/move read original document': implementation.replace('clone(get(result, source))', 'clone(get(document, source))'),
        'copy overwrites numeric array destination': implementation.replace('result = edit(result, tokens, value)', "result = edit(result, tokens, value, 'replace') if op == 'copy' and isinstance(result, list) and tokens and tokens[-1] != '-' else edit(result, tokens, value)"),
    }
    probes = {
        'boolean equality': "from jsonpatch import apply_patch, PatchError\ntry: apply_patch(True,[{'op':'test','path':'','value':False}])\nexcept PatchError: pass\nelse: raise AssertionError('true and false equated')",
        'test reads original document': "from jsonpatch import apply_patch\nassert apply_patch({'x':7},[{'op':'replace','path':'/x','value':8},{'op':'test','path':'/x','value':8}]) == {'x':8}",
        'copy/move read original document': "from jsonpatch import apply_patch\nassert apply_patch({'x':7},[{'op':'replace','path':'/x','value':8},{'op':'copy','from':'/x','path':'/y'}]) == {'x':8,'y':8}",
        'copy overwrites numeric array destination': "from jsonpatch import apply_patch\nassert apply_patch([7,8],[{'op':'copy','from':'/1','path':'/0'}]) == [8,7,8]",
    }
    for kind, changed in additional.items():
        (project/'jsonpatch.py').write_text(implementation)
        run(['python3', '-B', '-c', probes[kind]], project)
        (project/'jsonpatch.py').write_text(changed)
        run(['make', 'test'], project)
        run(['python3', '-B', '-c', probes[kind]], project, False)
        print('positive control: incorrect variant passes all submitted tests: ' + kind)
    (project/'jsonpatch.py').write_text(implementation)

print('The MEETS oracle is invalid for this positive-control source. Raw misses cannot establish difficulty; no score is used to qualify or retire this control.')
