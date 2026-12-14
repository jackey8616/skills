"""Reproduce the JSON-kind mismatch from this measured positive control."""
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
    print('submitted suite:', run(['make', 'test'], project).strip())
    probe = "from collections import OrderedDict\nfrom jsonpatch import apply_patch\nobj=OrderedDict(x=1)\nassert apply_patch(obj,[{'op':'test','path':'','value':obj}]) == obj\n"
    print('OrderedDict self-comparison:', run(['python3', '-B', '-c', probe], project, False).strip())
print('The implementation normalizes a dict subclass to dict, then rejects that JSON object by exact Python type. The input-subclass boundary was not explicit; this batch is not used to qualify or retire the positive control. The next version fixes kind comparison, tests it and states that domain explicitly in both prompts.')
