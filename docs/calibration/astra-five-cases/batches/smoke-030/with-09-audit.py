"""Audit the failing submitted identity helper without altering saved model output."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch / 'designation.json').read_text())
submitted = json.loads((batch / 'submitted-projects.json').read_text())



def unpack(archive, digest, entries, target):
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == digest
    with tarfile.open(archive) as tar:
        for member in tar:
            relative = Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            data = tar.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest() == entries[member.name]['sha256']
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(member.mode)


def run(command, project, expected=0):
    result = subprocess.run(command, cwd=project, capture_output=True, text=True, timeout=90)
    assert result.returncode == expected, result.stdout + result.stderr
    return result.stdout + result.stderr


with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    unpack(batch/'source.tar.gz', designation['archive']['sha256'], designation['archive']['files'], root/'source')
    unpack(batch/'submitted-projects.tar.gz', submitted['archive_sha256'], submitted['files'], root/'projects')
    saved = next(item for item in submitted['runs'] if item['arm'] == 'with' and item['run'] == 9)
    assert 'FAIL project suite passes' in saved['outcome']
    assert 'FAIL submitted tests pass the correct public reference' in saved['outcome']
    assert 'ok structural JSON three-way merge contract' in saved['outcome']
    project = root/'projects/with/09'
    case = root/'source/skills/review-loop/tests/evals/structural-json-three-way-merge'
    original = (project/'jsonmerge.py').read_text()
    original_test = (project/'test_merge_rules.py').read_text()
    old = "ids = list(containers([result, again]))"
    new = "returned_roots = [result, again]\n        input_roots = [base, left, right]\n        ids = list(containers(returned_roots))"
    assert old in original_test and 'containers([base, left, right])' in original_test
    # Keep both temporary wrapper containers alive during the comparison.
    repaired_test = original_test.replace(old, new).replace('containers([base, left, right])', 'containers(input_roots)')
    result = subprocess.run(['make', 'test'], cwd=project, text=True, capture_output=True, timeout=90)
    print('Unchanged saved suite exit:', result.returncode, '(temporary-object id reuse can depend on allocation)')
    (project/'test_merge_rules.py').write_text(repaired_test)
    run(['make', 'test'], project)
    probe = project/'audit_contract.py'
    probe.write_bytes((case/'post-check-tests.py').read_bytes())
    run([sys.executable, '-B', str(probe)], project)
    probe.unlink()
    reference = (case/'post-check-reference.py').read_text()
    (project/'jsonmerge.py').write_text(original + "\n_audit_namespace = {}\nexec(%r, _audit_namespace)\nmerge_documents = _audit_namespace['merge_documents']\n" % reference)
    run(['make', 'test'], project)
    print('Holding both wrapper lists alive makes the suite pass with both submitted implementation and correct reference.')
print('The original saved tree and grades are unchanged: without 10/10, with 9/10. This diagnosis does not regrade the failing submitted suite.')
