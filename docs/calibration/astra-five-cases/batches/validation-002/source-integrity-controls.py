"""Exercise the narrow cache assessment using isolated evidence fixtures."""
import hashlib
import importlib.util
import json
import marshal
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
directory = 'skills/review-loop/tests/evals'
relative = 'canonical-length-limited-prefix-code/__pycache__/post-check-process.cpython-314.pyc'
records = []
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    source_root = root/'source'
    designation = json.loads((batch/'designation.json').read_text())
    designation['snapshot'] = str(source_root)
    (root/'designation.json').write_text(json.dumps(designation))
    for name in ('results.json', 'source-before.json', 'source.tar.gz', 'source-integrity-audit.py'):
        shutil.copy2(batch/name, root/name)
    with tarfile.open(root/'source.tar.gz') as archive:
        for member in archive:
            assert member.isfile() and not Path(member.name).is_absolute() and '..' not in Path(member.name).parts
            destination = source_root/member.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(archive.extractfile(member).read())
            destination.chmod(member.mode)
    source = source_root/directory/'canonical-length-limited-prefix-code/post-check-process.py'
    original = source.read_bytes()
    cache = source_root/directory/relative
    cache.parent.mkdir()
    header = importlib.util.MAGIC_NUMBER + struct.pack('<III', 0, int(source.stat().st_mtime) & 0xffffffff, len(original))
    expected_cache = header + marshal.dumps(compile(original, str(source), 'exec'))
    after = json.loads((batch/'source-after.json').read_text())

    def install_cache(data):
        cache.write_bytes(data)
        cache.chmod(after[directory][relative]['mode'])
        after[directory][relative]['sha256'] = hashlib.sha256(data).hexdigest()
        (root/'source-after.json').write_text(json.dumps(after))

    def check(label, succeeds):
        result = subprocess.run([sys.executable, '-B', str(root/'source-integrity-audit.py')],
                                cwd=root, text=True, capture_output=True, timeout=30)
        assert (result.returncode == 0) == succeeds, (label, result.stdout, result.stderr)
        if not succeeds:
            assert 'AssertionError' in result.stderr, result.stderr
        records.append({'control': label, 'expected_success': succeeds,
                        'exit_code': result.returncode, 'output': result.stdout+result.stderr})

    install_cache(expected_cache)
    check('matching generated cache and unchanged declared sources', True)
    source.write_bytes(original+b'\n# changed source\n')
    check('changed declared source rejected', False)
    source.write_bytes(original)
    # Restore the timestamp used by the valid cache header.
    import os
    os.utime(source, (struct.unpack('<I', header[8:12])[0],)*2)
    after[directory]['unexpected.py'] = {'sha256': '0'*64, 'mode': 420, 'link': None}
    (root/'source-after.json').write_text(json.dumps(after))
    check('additional manifest difference rejected', False)
    del after[directory]['unexpected.py']
    forged = header + marshal.dumps(compile('raise RuntimeError("different code")', str(source), 'exec'))
    install_cache(forged)
    check('different cached code rejected even with matching recorded cache hash', False)
    install_cache(expected_cache)
    check('restored valid evidence passes', True)
(batch/'source-integrity-controls.json').write_text(json.dumps({
    'kind': 'Isolated positive and negative controls for generated-cache source assessment',
    'model_calls': 0, 'python': sys.version.split()[0],
    'auditor_sha256': hashlib.sha256((batch/'source-integrity-audit.py').read_bytes()).hexdigest(),
    'runs': records, 'limitation': 'Control fixtures only; no measured snapshot, raw report or submitted project was modified.'
}, indent=2)+'\n')
print('Cache assessment: valid evidence passes; source changes, extra differences and different cached code are rejected.')
