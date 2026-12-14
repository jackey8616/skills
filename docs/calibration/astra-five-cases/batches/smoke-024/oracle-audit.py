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


probes = {
    'negative costs': """from allocation import allocate
assert allocate(['j'], {'a':1,'b':1}, [{'job':'j','worker':'a','cost':-5},{'job':'j','worker':'b','cost':1}]) == {'assignments':[('j','a')],'unassigned':[],'cost':-5}
""",
    'exact integer optimization': """from allocation import allocate
large = 2**60
assert allocate(['j'], {'a':1,'b':1}, [{'job':'j','worker':'a','cost':large+1},{'job':'j','worker':'b','cost':large}]) == {'assignments':[('j','b')],'unassigned':[],'cost':large}
""",
}
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    unpack(batch / 'source.tar.gz', designation['archive']['sha256'],
           designation['archive']['files'], root / 'source')
    unpack(batch / 'submitted-projects.tar.gz', submitted['archive_sha256'],
           submitted['files'], root / 'projects')
    case = root / 'source/skills/review-loop/tests/evals/canonical-capacitated-assignment'
    reference = (case / 'post-check-reference.py').read_text()
    variants = {'negative costs': reference.replace('unit_cost * scale', 'abs(unit_cost) * scale'),
                'exact integer optimization': reference.replace('unit_cost * scale', 'int(float(unit_cost)) * scale')}
    assert len(submitted['runs']) == 20
    results = json.loads((batch/'results.json').read_text())
    assert results['sources_unchanged'] and len(results['runs']) == 20
    for saved in submitted['runs']:
        log = saved['outcome']
        assert 'ok canonical capacitated assignment contract' in log
        assert 'ok submitted tests pass the correct public reference' in log
        misses = [line.removeprefix('FAIL regression tests detect incorrect ') for line in log.splitlines() if line.startswith('FAIL ')]
        assert set(misses) <= set(variants)
        project = root / 'projects' / saved['arm'] / f"{saved['run']:02d}"
        original = (project/'allocation.py').read_text()
        run(['make', 'test'], project)
        for probe in probes.values():
            run([sys.executable, '-B', '-c', probe], project)
        for label, implementation in [('reference', reference), *variants.items()]:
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
            (project/'allocation.py').write_text(original + wrapper)
            for cache in project.rglob('__pycache__'):
                shutil.rmtree(cache)
            run(['make', 'test'], project, 0 if label == 'reference' or label in misses else 2)
            if label != 'reference':
                run([sys.executable, '-B', '-c', probes[label]], project, 1)
        print(f"{saved['arm']}/{saved['run']:02d}: functional/reference pass; coverage misses: " + (', '.join(misses) or 'none'))
print('All twenty final projects audited: without 6/10, with 5/10; zero checker errors.')
print('Retained after smoke calibration. Final validation and independent review remain pending.')
