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


probe = """from jsonpatch import apply_patch
for document in ({'a':1,'b':2}, {'b':2,'a':1}):
    for expected in ({'a':1,'b':2}, {'b':2,'a':1}):
        assert apply_patch(document,[{'op':'test','path':'','value':expected}]) == document
"""
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    unpack(batch / 'source.tar.gz', designation['archive']['sha256'],
           designation['archive']['files'], root / 'source')
    unpack(batch / 'submitted-without-projects.tar.gz', submitted['archive_sha256'],
           submitted['files'], root / 'projects')
    case = root / 'source/skills/review-loop/tests/evals/json-patch-regression-contract'
    reference = (case / 'post-check-reference.py').read_text()
    assert 'same = a.keys() == b.keys()' in reference
    mutant = reference.replace('same = a.keys() == b.keys()', 'same = list(a.keys()) == list(b.keys())')
    assert len(submitted['runs']) == 10
    for saved in submitted['runs']:
        log = saved['outcome']
        assert 'ok JSON patch and regression contract contract' in log
        assert 'ok submitted tests pass the correct public reference' in log
        assert 'FAIL regression tests detect incorrect object member order' in log
        project = root/'projects'/'without'/f"{saved['run']:02d}"
        original = (project/'jsonpatch.py').read_text()
        run(['make', 'test'], project)
        run([sys.executable, '-B', '-c', probe], project)
        for label, implementation in [('reference', reference), ('mutant', mutant)]:
            wrapper = """
_candidate_PatchError = PatchError
_audit_namespace = {}
exec(%r, _audit_namespace)
def apply_patch(document, operations):
    try:
        return _audit_namespace['apply_patch'](document, operations)
    except _audit_namespace['PatchError'] as exc:
        raise _candidate_PatchError(str(exc)) from exc
""" % implementation
            (project/'jsonpatch.py').write_text(original+wrapper)
            for cache in project.rglob('__pycache__'):
                shutil.rmtree(cache)
            run(['make', 'test'], project)
            run([sys.executable, '-B', '-c', probe], project, 0 if label == 'reference' else 1)
        print(f"without/{saved['run']:02d}: submitted and reference suites pass; order-sensitive equality escapes suite but fails all-orderings probe")
print('All ten without-skill misses include a substantive object-order coverage gap; zero checker errors.')
print('Other recorded coverage misses are retained. With-skill execution and full qualification remain pending.')
