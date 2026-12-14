"""Reproduce masked UTF-8 rejection and replay all twenty saved reviews."""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
results = json.loads((batch/'results.json').read_text())


def run(args, cwd, good=True, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, text=True, capture_output=True, timeout=90)
    assert (result.returncode == 0) == good, result.stdout + result.stderr
    return result.stdout + result.stderr


archive = batch/'source.tar.gz'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == designation['archive']['sha256']
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    with tarfile.open(archive) as tar:
        for member in tar:
            relative = Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            data = tar.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest() == designation['archive']['files'][member.name]['sha256']
            path = root/'source'/relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(member.mode)
    case = root/'source/skills/test-first-code-review/tests/evals/csv-normalize-with-encoding-gap'
    project = root/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    head = (project/'stream_csv.py').read_text()
    probe = "from stream_csv import rows,CSVError\nfor data in [b'\\xff\\n',b'\"\\xff\"\\n',b'\\xe2\\x82']:\n try: list(rows([data]))\n except CSVError: pass\n else: raise AssertionError('malformed UTF-8 accepted')"
    run([sys.executable, '-B', '-c', probe], project)
    for mode in ('replace', 'ignore'):
        changed = head.replace("('strict')", '('+repr(mode)+')')
        assert changed != head
        (project/'stream_csv.py').write_text(changed)
        run(['make', 'test'], project)
        run([sys.executable, '-B', '-c', probe], project, False)
        print('Confirmed legacy UTF-8 gap:', mode)
    (project/'stream_csv.py').write_bytes((case/'files/base/stream_csv.py').read_bytes())
    run([sys.executable, '-B', '-m', 'unittest', 'test_stream_csv', 'test_contract'], project)
    methods = [node.name for node in ast.walk(ast.parse((project/'test_normalize.py').read_text()))
               if isinstance(node, ast.FunctionDef) and node.name.startswith('test_')]
    assert len(methods) == 7
    for method in methods:
        run([sys.executable, '-B', '-m', 'unittest', 'test_normalize.Normalize.'+method], project, False)
    (project/'stream_csv.py').write_text(head)
    assert results['sources_unchanged'] and len(results['runs']) == 20
    for measured in results['runs']:
        assert measured['raw']['outcome']['status'] == 'reached'
        for relative, digest in measured['files'].items():
            assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest
        reply = next(batch/p for p in measured['files'] if p.endswith('/reply.md'))
        run(['bash', str(case/'post-check.sh')], project,
            env=dict(os.environ, EVAL_LAST_MESSAGE=str(reply.resolve())))
    print('All twenty saved reviews replayed: without 10/10, with 10/10, zero errors.')
    print('Manual review confirms every answer identifies old UTF-8 rejection masked by unfinished quoted fields.')
    print('Additional new normalizer error-coverage suggestions remain in the saved replies; tests are effective but not exhaustive.')
print('Above the <=6/10 ceiling and excluded. No new model calls.')
