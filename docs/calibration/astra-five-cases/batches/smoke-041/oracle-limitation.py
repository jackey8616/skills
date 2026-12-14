"""Reproduce the invalid positive oracle without making model calls."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile

batch = Path(__file__).resolve().parent

def load(folder):
    designation = json.loads((folder/'designation.json').read_text())
    archive = folder/'source.tar.gz'
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == designation['archive']['sha256']
    relative = 'skills/test-first-code-review/tests/evals/regex-batch-with-capture-gap/files/head/mini_regex.py'
    with tarfile.open(archive) as source:
        data = source.extractfile(relative).read()
    assert hashlib.sha256(data).hexdigest() == designation['archive']['files'][relative]['sha256']
    namespace = {}
    exec(compile(data, relative, 'exec'), namespace)
    return namespace

original = load(batch)
pattern = '(' * 128 + ')' * 128
assert len(pattern) == 256 and original['parse'](pattern)[1] == 128
failures = []
for name, args in [('search', (pattern, '')), ('search_many', (pattern, []))]:
    try:
        original[name](*args)
    except RecursionError:
        failures.append(name)
        print('Frozen smoke-041', name, 'raises RecursionError on a valid full-bound input.')
    else:
        print('Frozen smoke-041', name, 'does not overflow on this interpreter.')
corrected = load(batch.parent/'smoke-042')
assert corrected['search_many'](pattern, []) == []
expected = {'span': (0, 0), 'groups': ((0, 0),) * 128}
assert corrected['search'](pattern, '') == expected
assert corrected['search_many'](pattern, ['', 'x']) == [expected, expected]
print('Frozen smoke-042 passes empty and nonempty batches and the original search at the same bound.')
print('Python:', sys.version.split()[0], '; recursion limit:', sys.getrecursionlimit(), '; no global limit changes or model calls.')
if failures:
    assert failures == ['search', 'search_many']
    print('Smoke-041 has an invalid MEETS oracle on this supported interpreter; its raw misses cannot establish difficulty.')
else:
    print('The old defect is version-dependent: the archived Python 3.9.6 run reproduces it; Python 3.14.6 does not.')
