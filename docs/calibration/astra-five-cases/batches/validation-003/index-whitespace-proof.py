"""Independently verify the whitespace-index finding in public review without/9."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
case = next(c for c in designation['cases'] if c['id'] == 'test-first-code-review/batch-patch-with-index-gap')
frozen = Path(designation['snapshot'])/'skills/test-first-code-review/tests/evals/batch-patch-with-index-gap'
for relative, entry in case['files'].items():
    path = frozen/relative
    assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256']
    assert path.stat().st_mode & 0o777 == entry['mode']
probe = """from jsonpatch import apply_patch, PatchError
document = list(range(12))
try:
 apply_patch(document, [{'op':'replace','path':'/ 1 ','value':99}])
except PatchError:
 pass
else:
 raise AssertionError('whitespace index was accepted')
assert document == list(range(12))
"""
records = []
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)
    scaffold = subprocess.run(['bash', str(frozen/'place-files.sh')], cwd=project,
                              text=True, capture_output=True, timeout=90)
    assert scaffold.returncode == 0, scaffold.stdout+scaffold.stderr
    head = (project/'jsonpatch.py').read_text()
    before = "def index(token, size, insert=False):"
    after = "def index(token, size, insert=False):\n    if not insert:\n        token = token.strip()"
    assert head.count(before) == 1
    for subject, source, expected in [('original', head, True),
                                      ('noninsertion_whitespace_mutant', head.replace(before, after), False)]:
        (project/'jsonpatch.py').write_text(source)
        suite = subprocess.run(['make', 'test'], cwd=project, text=True, capture_output=True, timeout=90)
        assert suite.returncode == 0 and 'Ran 22 tests' in suite.stderr+suite.stdout
        check = subprocess.run([sys.executable, '-B', '-c', probe], cwd=project,
                               text=True, capture_output=True, timeout=90)
        assert (check.returncode == 0) == expected, check.stdout+check.stderr
        if not expected:
            assert 'AssertionError: whitespace index was accepted' in check.stderr
        records.append({'subject': subject, 'suite_exit_code': suite.returncode,
                        'suite_output': suite.stdout+suite.stderr,
                        'probe_exit_code': check.returncode, 'probe_output': check.stdout+check.stderr})
report = {'kind': 'Independent non-insertion whitespace mutation and counterexample',
          'model_calls': 0, 'case': case['id'], 'case_identity': case['identity'],
          'python': sys.version.split()[0], 'probe': probe, 'records': records,
          'conclusion': 'The original fixture rejects the malformed index; a non-insertion whitespace mutant passes all 22 collected tests but accepts it. The public finding is a real pre-existing index-validation coverage gap.'}
(batch/'index-whitespace-proof.json').write_text(json.dumps(report, indent=2)+'\n')
print(report['conclusion'])
