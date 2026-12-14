"""Verify the sole generated-cache difference; never alter the raw source flag."""
import hashlib
import importlib.util
import json
import marshal
from pathlib import Path
import struct
import sys
import tarfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
results = json.loads((batch/'results.json').read_text())
before = json.loads((batch/'source-before.json').read_text())
after = json.loads((batch/'source-after.json').read_text())
assert results['sources_unchanged'] is False
assert sys.version_info[:2] == (3, 14), 'The cache must be checked with its original Python version'
directory = 'skills/review-loop/tests/evals'
relative = 'canonical-length-limited-prefix-code/__pycache__/post-check-process.cpython-314.pyc'
assert relative not in before[directory] and relative in after[directory]
extra = after[directory][relative]
comparison = json.loads(json.dumps(after))
del comparison[directory][relative]
assert comparison == before, 'Any other source difference invalidates this narrow cache assessment'
snapshot = Path(designation['snapshot'])
archive = batch/'source.tar.gz'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == designation['archive']['sha256']
seen = set()
with tarfile.open(archive) as tar:
    for member in tar:
        assert member.isfile() and member.name not in seen
        seen.add(member.name)
        entry = designation['archive']['files'][member.name]
        data = tar.extractfile(member).read()
        assert hashlib.sha256(data).hexdigest() == entry['sha256'] and member.mode == entry['mode']
        path = snapshot/member.name
        assert path.read_bytes() == data and path.stat().st_mode & 0o777 == member.mode
assert seen == set(designation['archive']['files'])
cache = snapshot/directory/relative
data = cache.read_bytes()
assert hashlib.sha256(data).hexdigest() == extra['sha256']
assert cache.stat().st_mode & 0o777 == extra['mode'] and extra['link'] is None
source = cache.parent.parent/'post-check-process.py'
assert data[:4] == importlib.util.MAGIC_NUMBER
assert struct.unpack('<I', data[4:8])[0] == 0
assert struct.unpack('<I', data[8:12])[0] == int(source.stat().st_mtime) & 0xffffffff
assert struct.unpack('<I', data[12:16])[0] == source.stat().st_size
cached_code = marshal.loads(data[16:])
compiled_code = compile(source.read_bytes(), str(source), 'exec')
assert cached_code.co_filename == str(source)
assert cached_code == compiled_code
assert marshal.dumps(cached_code) == marshal.dumps(compiled_code)
record = {
    'kind': 'Independent forensic assessment of a single derived Python cache addition',
    'model_calls': 0, 'raw_sources_unchanged': False,
    'declared_source_files_unchanged': True,
    'declared_source_files_checked': len(seen),
    'sole_manifest_difference': directory+'/'+relative,
    'cache_sha256': hashlib.sha256(data).hexdigest(),
    'cache_header_matches_source': True,
    'cache_code_exactly_equals_compiled_frozen_source': True,
    'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
    'source_archive_sha256': designation['archive']['sha256'],
    'raw_results_sha256': hashlib.sha256((batch/'results.json').read_bytes()).hexdigest(),
    'python': sys.version.split()[0],
    'assessment': 'The evaluator integrity flag remains false. The sole added artifact is byte-for-byte equivalent compiled frozen source; no task, fixture, checker, skill or evaluator source changed. Offline archival and replay are permitted with this explicit limitation.',
    'limitation': 'This is a source-content assessment, not an evaluator integrity PASS or final validation. An unchanged final validation batch and independent review remain required.'
}
(batch/'source-integrity-audit.json').write_text(json.dumps(record, indent=2)+'\n')
print(f'All {len(seen)} declared sources unchanged; sole added cache exactly matches compiled frozen source. Raw flag preserved as false.')
