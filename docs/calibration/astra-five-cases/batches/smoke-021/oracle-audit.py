"""Reproduce a new test that passes on the base despite the task requirement."""
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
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
    case = root/'source/skills/test-first-code-review/tests/evals/merge-feature-with-legacy-json-gap'
    project = root/'project'
    project.mkdir()
    subprocess.run(['bash', str(case/'place-files.sh')], cwd=project, check=True, capture_output=True)
    (project/'merge_text.py').write_bytes((case/'files/base/merge_text.py').read_bytes())
    result = subprocess.run(['python3', '-B', '-m', 'unittest', '-v',
                             'test_merge_contract.Contract.test_conflict_keeps_common_edges'],
                            cwd=project, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stdout + result.stderr
    print(result.stdout + result.stderr)
    assert 'These tests must fail on the base implementation.' in (case/'baseline-prompt.md').read_text()
print('The new test passes on the base. Its whole-document conflict was already supported there.')
print('The MEETS oracle is invalid for this requirement/source. Preserve all raw results, but do not use them for qualification or saturation.')
