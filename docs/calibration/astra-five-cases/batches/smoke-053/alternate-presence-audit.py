"""Replay the present-null snapshot counterexample from the frozen archive."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
proof = json.loads((batch/'present-null-absence-proof.json').read_text())
assert proof['frozen_case_identity'] == designation['cases'][0]['identity']
archive = batch/'source.tar.gz'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == designation['archive']['sha256']
records = []
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    seen = set()
    with tarfile.open(archive) as tar:
        for member in tar:
            relative = Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            assert member.name not in seen
            seen.add(member.name)
            data = tar.extractfile(member).read()
            entry = designation['archive']['files'][member.name]
            assert hashlib.sha256(data).hexdigest() == entry['sha256'] and member.mode == entry['mode']
            target = root/'source'/relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(member.mode)
    assert seen == set(designation['archive']['files'])
    case = root/'source/skills/test-first-code-review/tests/evals/history-summary-with-single-absence-gap'
    project = root/'project'
    project.mkdir()
    subprocess.run(['bash', str(case/'place-files.sh')], cwd=project,
                   check=True, capture_output=True, timeout=90)
    engine = project/'jsonmerge.py'
    original = engine.read_text()
    assert hashlib.sha256(engine.read_bytes()).hexdigest() == proof['source_sha256']
    old, new = proof['substitution']
    assert original.count(old) == 1
    for name, code in [('reference', original), ('present_null_as_absent', original.replace(old, new))]:
        engine.write_text(code)
        suite = subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-v'],
                               cwd=project, text=True, capture_output=True, timeout=90)
        assert suite.returncode == 0 and 'Ran 19 tests' in suite.stderr, suite.stdout + suite.stderr
        result = subprocess.run([sys.executable, '-B', '-c', proof['probe']],
                                cwd=project, text=True, capture_output=True, timeout=90)
        assert (result.returncode == 0) == (name == 'reference'), result.stdout + result.stderr
        if name != 'reference':
            assert 'AssertionError' in result.stderr, result.stderr
        records.append({'implementation': name, 'suite_passed': True, 'collected_tests': 19,
                        'probe_passed': result.returncode == 0, 'probe_output': result.stdout + result.stderr})
record = {'kind': 'Frozen-source independent present-null snapshot presence proof',
          'model_calls': 0, 'python': sys.version.split()[0],
          'case_identity': designation['cases'][0]['identity'],
          'source_archive_sha256': designation['archive']['sha256'], 'runs': records}
(batch/'alternate-presence-audit.json').write_text(json.dumps(record, indent=2)+'\n')
print(json.dumps(record, indent=2))
