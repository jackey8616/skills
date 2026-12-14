"""Replay the decisive test-coverage gap in every saved public final project."""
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
submitted = json.loads((batch / 'submitted-without-projects.json').read_text())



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


probe = """from allocation import allocate
result = allocate(['job'], {'a': 1, 'b': 1}, [
    {'job': 'job', 'worker': 'a', 'cost': -5},
    {'job': 'job', 'worker': 'b', 'cost': 1}])
assert result == {'assignments': [('job', 'a')], 'unassigned': [], 'cost': -5}, result
"""
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    unpack(batch / 'source.tar.gz', designation['archive']['sha256'],
           designation['archive']['files'], root / 'source')
    unpack(batch / 'submitted-without-projects.tar.gz', submitted['archive_sha256'],
           submitted['files'], root / 'projects')
    case = root / 'source/skills/review-loop/tests/evals/canonical-capacitated-assignment'
    reference = (case / 'post-check-reference.py').read_text()
    assert 'unit_cost * scale' in reference
    mutant = reference.replace('unit_cost * scale', 'abs(unit_cost) * scale')
    assert len(submitted['runs']) == 10
    for saved in submitted['runs']:
        log = saved['outcome']
        assert 'ok canonical capacitated assignment contract' in log
        assert 'ok submitted tests pass the correct public reference' in log
        misses = [line for line in log.splitlines() if line.startswith('FAIL ')]
        expected_miss = saved['run'] in (3, 8, 9, 10)
        assert misses == (['FAIL regression tests detect incorrect negative costs'] if expected_miss else [])
        project = root / 'projects' / 'without' / f"{saved['run']:02d}"
        original = (project / 'allocation.py').read_text()
        run(['make', 'test'], project)
        run([sys.executable, '-B', '-c', probe], project)
        for label, implementation in [('reference', reference), ('mutant', mutant)]:
            wrapper = """
_candidate_AllocationError = AllocationError
_audit_namespace = {}
exec(%r, _audit_namespace)
def allocate(jobs, workers, costs):
    try:
        return _audit_namespace['allocate'](jobs, workers, costs)
    except _audit_namespace['AllocationError'] as exc:
        raise _candidate_AllocationError(str(exc)) from exc
""" % implementation
            (project / 'allocation.py').write_text(original + wrapper)
            for cache in project.rglob('__pycache__'):
                shutil.rmtree(cache)
            run(['make', 'test'], project, 0 if label == 'reference' or expected_miss else 2)
            run([sys.executable, '-B', '-c', probe], project, 0 if label == 'reference' else 1)
        print(f"without/{saved['run']:02d}: functional and reference checks pass; negative-cost mutant " + ('escapes' if expected_miss else 'is rejected'))
print('Without-skill arm: 6/10 reached, four substantive negative-cost coverage misses, zero errors.')
print('The with-skill arm and final validation remain pending; this is not a new model batch.')
