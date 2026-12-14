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
results = json.loads((batch / 'results.json').read_text())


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


probe = """from merge_text import merge3
left = ['line']
right = ['line']
base = ['old']
result = merge3(base, left, right)
assert result == [('ok', ['line'])]
result[0][1].append('changed')
assert left == ['line'] and right == ['line'] and base == ['old']
"""
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    unpack(batch / 'source.tar.gz', designation['archive']['sha256'],
           designation['archive']['files'], root / 'source')
    unpack(batch / 'submitted-projects.tar.gz', submitted['archive_sha256'],
           submitted['files'], root / 'projects')
    case = root / 'source/skills/review-loop/tests/evals/canonical-three-way-merge'
    reference = (case / 'post-check-reference.py').read_text()
    assert reference.count('return output') == 1
    mutant = reference.replace('return output', "return [('ok', left)] if left == right and left else output")
    assert results['sources_unchanged'] and len(results['runs']) == 20
    for saved in results['runs']:
        assert saved['raw']['status'] == 'missed'
        for relative, digest in saved['files'].items():
            assert hashlib.sha256((batch / relative).read_bytes()).hexdigest() == digest
        log = next((batch / p).read_text() for p in saved['files'] if p.endswith('/outcome.txt'))
        assert 'Traceback' not in log
        assert 'ok canonical three-way merge contract' in log
        assert 'FAIL regression tests detect incorrect payload independence' in log
        project = root / 'projects' / saved['arm'] / f"{saved['run']:02d}"
        original = (project / 'merge_text.py').read_text()
        run(['make', 'test'], project)
        run([sys.executable, '-B', '-c', probe], project)
        for label, implementation in [('reference', reference), ('mutant', mutant)]:
            wrapper = """
_candidate_MergeError = MergeError
_audit_namespace = {}
exec(%r, _audit_namespace)
def merge3(base, left, right):
    try:
        return _audit_namespace['merge3'](base, left, right)
    except _audit_namespace['MergeError'] as exc:
        raise _candidate_MergeError(str(exc)) from exc
""" % implementation
            (project / 'merge_text.py').write_text(original + wrapper)
            for cache in project.rglob('__pycache__'):
                shutil.rmtree(cache)
            run(['make', 'test'], project)
            run([sys.executable, '-B', '-c', probe], project, 0 if label == 'reference' else 1)
        print(f"{saved['arm']}/{saved['run']:02d}: submitted and reference suites pass; alias mutant escapes suite but fails public-contract probe")
print('20/20 substantive coverage misses; 0 checker errors. Smoke ceiling met for this unchanged identity; final validation pending.')
