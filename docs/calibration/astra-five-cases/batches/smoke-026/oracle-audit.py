"""Reproduce each observed JSON Patch regression gap in saved public projects."""
import hashlib
import importlib.util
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
repair = json.loads((batch/'cause-preserving-recheck/designation.json').read_text())
for relative, digest in repair['files'].items():
    assert hashlib.sha256((batch/'cause-preserving-recheck'/relative).read_bytes()).hexdigest() == digest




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
    result = process.run(command, project)
    assert result.returncode == expected, result.stdout
    return result.stdout


probes = {}
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    unpack(batch/'source.tar.gz', designation['archive']['sha256'], designation['archive']['files'], root/'source')
    unpack(batch/'submitted-projects.tar.gz', submitted['archive_sha256'], submitted['files'], root/'projects')
    case = root/'source/skills/review-loop/tests/evals/json-patch-regression-contract'
    reference = (case/'post-check-reference.py').read_text()
    variants = json.loads((case/'post-check-variants.json').read_text())
    spec = importlib.util.spec_from_file_location('audit_process', case/'post-check-process.py')
    process = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(process)
    assert len(submitted['runs']) == 20
    rechecked = []
    for saved in submitted['runs']:
        log = saved['outcome']
        assert 'ok JSON patch and regression contract contract' in log
        assert 'ok submitted tests pass the correct public reference' in log
        assert 'Traceback' not in log and 'Timed out' not in log
        prefix = 'FAIL regression tests detect incorrect '
        failures = [line for line in log.splitlines() if line.startswith('FAIL ')]
        assert all(line.startswith(prefix) for line in failures)
        misses = [line[len(prefix):] for line in failures]
        project = root/'projects'/saved['arm']/f"{saved['run']:02d}"
        original = (project/'jsonpatch.py').read_text()
        run(['make', 'test'], project)
        contract = project/'audit_contract.py'
        contract.write_bytes((case/'post-check-tests.py').read_bytes())
        run([sys.executable, '-B', str(contract)], project)
        contract.unlink()
        for probe in probes.values():
            run([sys.executable, '-B', '-c', probe], project)
        corrected_misses = []
        for name in ['reference', *variants]:
            implementation = reference
            for old, new in variants.get(name, []):
                assert old in implementation
                implementation = implementation.replace(old, new)
            wrapper = "\n_audit_namespace = {}\nexec(%r, _audit_namespace)\n_audit_namespace['PatchError'] = PatchError\napply_patch = _audit_namespace['apply_patch']\n" % implementation
            (project/'jsonpatch.py').write_text(original + wrapper)
            for cache in project.rglob('__pycache__'):
                shutil.rmtree(cache)
            result = process.run(['make', 'test'], project)
            suite = result.stdout
            if name == 'reference':
                assert result.returncode == 0, suite
                for probe in probes.values():
                    run([sys.executable, '-B', '-c', probe], project)
            else:
                assert result.returncode == 0 or (result.returncode == 2 and 'FAILED (' in suite), suite
                if result.returncode == 0:
                    corrected_misses.append(name)
                # Independently verify every semantic mutant violates the public contract.
                contract.write_bytes((case/'post-check-tests.py').read_bytes())
                run([sys.executable, '-B', str(contract)], project, 1)
                contract.unlink()
                if name in probes:
                    run([sys.executable, '-B', '-c', probes[name]], project, 1)
        (project/'jsonpatch.py').write_bytes((case/'files/jsonpatch.py').read_bytes())
        run(['make', 'test'], project, 2)
        rechecked.append({'arm':saved['arm'], 'run':saved['run'], 'original_misses':misses,
                          'corrected_misses':corrected_misses, 'status':'missed' if corrected_misses else 'reached'})
        print(f"{saved['arm']}/{saved['run']:02d}: original and correct reference pass; corrected escaped controls: {corrected_misses}", flush=True)
summary = {arm:{'runs':sum(r['arm']==arm for r in rechecked), 'reached':sum(r['arm']==arm and r['status']=='reached' for r in rechecked), 'missed':sum(r['arm']==arm and r['status']=='missed' for r in rechecked), 'errors':0} for arm in ('without','with')}
record = {'kind':'offline saved-final-tree replay with cause-preserving adapter; zero new model calls', 'repair':'cause-preserving-recheck/designation.json', 'runs':rechecked, 'summary':summary}
(batch/'recheck.json').write_text(json.dumps(record,indent=2)+'\n')
print('Audited all twenty public final projects:', json.dumps(summary,sort_keys=True))
print('Final validation remains pending; this is offline replay, not new model calls.')
