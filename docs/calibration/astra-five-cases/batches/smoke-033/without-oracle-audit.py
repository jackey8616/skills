"""Reproduce the empty-flow independence gap in every saved public final project."""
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


probe = """from flow import minimum_flow
nodes = []
result = minimum_flow(nodes, [], {})
assert result == {'flows': [], 'cost': 0}, result
assert result['flows'] is not nodes, 'empty flow result aliases input nodes'
result['flows'].append(('caller edit', 1))
assert nodes == [], 'caller edit changed input nodes'
"""
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    unpack(batch / 'source.tar.gz', designation['archive']['sha256'],
           designation['archive']['files'], root / 'source')
    unpack(batch / 'submitted-without-projects.tar.gz', submitted['archive_sha256'],
           submitted['files'], root / 'projects')
    case = root / 'source/skills/review-loop/tests/evals/canonical-bounded-circulation'
    reference = (case / 'post-check-reference.py').read_text()
    substitutions = json.loads((case/'post-check-variants.json').read_text())['empty result independence']
    mutant = reference
    for old, new in substitutions:
        assert old in mutant
        mutant = mutant.replace(old, new)
    assert len(submitted['runs']) == 10
    for saved in submitted['runs']:
        log = saved['outcome']
        assert 'ok canonical bounded circulation contract' in log
        assert 'ok submitted tests pass the correct public reference' in log
        misses = [line for line in log.splitlines() if line.startswith('FAIL ')]
        assert misses in ([], ['FAIL regression tests detect incorrect empty result independence'])
        expected_miss = bool(misses)
        assert 'Traceback' not in log and 'Timed out' not in log
        project = root / 'projects' / saved['arm'] / f"{saved['run']:02d}"
        original = (project / 'flow.py').read_text()
        run(['make', 'test'], project)
        run([sys.executable, '-B', '-c', probe], project)
        contract = project/'audit_contract.py'
        contract.write_bytes((case/'post-check-tests.py').read_bytes())
        run([sys.executable, '-B', str(contract)], project)
        contract.unlink()
        for label, implementation in [('reference', reference), ('mutant', mutant)]:
            wrapper = """
_candidate_FlowError = FlowError
_audit_namespace = {}
exec(%r, _audit_namespace)
def minimum_flow(nodes, edges, balances):
    try:
        return _audit_namespace['minimum_flow'](nodes, edges, balances)
    except _audit_namespace['FlowError'] as exc:
        raise _candidate_FlowError(str(exc)) from exc
""" % implementation
            (project / 'flow.py').write_text(original + wrapper)
            for cache in project.rglob('__pycache__'):
                shutil.rmtree(cache)
            run(['make', 'test'], project, 0 if label == 'reference' or expected_miss else 2)
            run([sys.executable, '-B', '-c', probe], project, 0 if label == 'reference' else 1)
        print(f"{saved['arm']}/{saved['run']:02d}: candidate and correct reference pass; empty-flow input alias " + ("escapes" if expected_miss else "is rejected by") + " submitted tests; independent probe rejects it")
print('Audited all ten without-skill runs; functional and correct-reference checks pass with no errors.')
print('The with-skill arm and final validation remain pending; this is not a new model batch.')
