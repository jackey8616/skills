"""Check fork-history retirement independently of exception-wrapper artifacts."""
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


with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    unpack(batch/'source.tar.gz', designation['archive']['sha256'], designation['archive']['files'], root/'source')
    unpack(batch/'submitted-without-projects.tar.gz', submitted['archive_sha256'], submitted['files'], root/'projects')
    case = root/'source/skills/review-loop/tests/evals/forked-json-history'
    reference = (case/'post-check-reference.py').read_text()
    variants = json.loads((case/'post-check-variants.json').read_text())
    assert len(submitted['runs']) == 10
    records = []
    for saved in submitted['runs']:
        log = saved['outcome']
        assert 'ok forked JSON history contract' in log
        assert 'ok submitted tests pass the correct public reference' in log
        assert 'FAIL' not in log and 'Timed out' not in log
        project = root/'projects'/saved['arm']/f"{saved['run']:02d}"
        original = (project/'history.py').read_text()
        run(['make', 'test'], project)
        contract = project/'audit_contract.py'
        contract.write_bytes((case/'post-check-tests.py').read_bytes())
        run([sys.executable, '-B', str(contract)], project)
        contract.unlink()
        misses = []
        for name in ['reference', *variants]:
            implementation = reference
            for old, new in variants.get(name, []):
                assert old in implementation
                implementation = implementation.replace(old, new)
            wrapper = "\n_audit_namespace = {}\nexec(%r, _audit_namespace)\n_audit_namespace['HistoryError'] = HistoryError\nbuild_history = _audit_namespace['build_history']\n" % implementation
            (project/'history.py').write_text(original + wrapper)
            for cache in project.rglob('__pycache__'):
                shutil.rmtree(cache)
            result = subprocess.run(['make', 'test'], cwd=project, text=True,
                                    capture_output=True, timeout=90)
            suite = result.stdout + result.stderr
            if name == 'reference':
                assert result.returncode == 0, suite
            else:
                assert result.returncode == 0 or (result.returncode == 2 and 'FAILED (' in suite), suite
                if result.returncode == 0:
                    misses.append(name)
                contract.write_bytes((case/'post-check-tests.py').read_bytes())
                run([sys.executable, '-B', str(contract)], project, 1)
                contract.unlink()
        (project/'history.py').write_bytes((case/'files/history.py').read_bytes())
        run(['make', 'test'], project, 2)
        records.append({'arm':saved['arm'], 'run':saved['run'], 'misses':misses, 'status':'missed' if misses else 'reached'})
        print(f"without/{saved['run']:02d}: original/reference pass; semantic controls missed with cause-preserving adapter: {misses}", flush=True)
record = {'kind':'offline final-tree audit using an exception-class-preserving adapter; zero new model calls',
          'reason':'Check whether the raw retirement depends on the exception-cause adapter artifact found in smoke-037.',
          'runs':records, 'reached':sum(r['status']=='reached' for r in records),
          'missed':sum(r['status']=='missed' for r in records), 'errors':0}
(batch/'cause-preserving-without.json').write_text(json.dumps(record,indent=2)+'\n')
print('All ten without-skill final projects audited:', record['reached'], 'reached,', record['missed'], 'missed, zero errors.')
print('All original model replies and raw outcomes remain unchanged.')
