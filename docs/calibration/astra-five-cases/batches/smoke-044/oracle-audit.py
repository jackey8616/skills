"""Reproduce ineffective descendant capture clearing and replay all saved reviews."""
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
    case = root/'source/skills/test-first-code-review/tests/evals/regex-batch-with-descendant-gap'
    project = root/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    head = (project/'mini_regex.py').read_text()
    old, replacement = 'for index in range(node[1], node[3]):', 'for index in (node[1], *_direct_capture_ids(node[2])):'
    helper = "def _direct_capture_ids(node):\n    result, pending = [], [node]\n    while pending:\n        item = pending.pop()\n        if item[0] == 'cap':\n            result.append(item[1])\n        elif item[0] in ('seq', 'alt'):\n            pending.extend(item[1])\n        elif item[0] == 'repeat':\n            pending.append(item[1])\n    return result\n\n"
    assert head.count(old) == 1
    probe = "from mini_regex import search\nassert search('(((a))?b)+','abb') == {'span':(0,3),'groups':((2,3),None,None)}"
    run([sys.executable, '-B', '-c', probe], project)
    (project/'mini_regex.py').write_text(helper + head.replace(old, replacement))
    run(['make', 'test'], project)
    run([sys.executable, '-B', '-c', probe], project, False)
    print('Confirmed descendant-reset gap: shallow capture clearing passes the suite; an independent participating-grandchild probe exposes it.')
    (project/'mini_regex.py').write_bytes((case/'files/base/mini_regex.py').read_bytes())
    run([sys.executable, '-B', '-m', 'unittest', 'test_mini_regex', 'test_contract'], project)
    methods = [node.name for node in ast.walk(ast.parse((project/'test_batch.py').read_text()))
               if isinstance(node, ast.FunctionDef) and node.name.startswith('test_')]
    assert len(methods) == 8
    for method in methods:
        run([sys.executable, '-B', '-m', 'unittest', 'test_batch.Batch.'+method], project, False)
    (project/'mini_regex.py').write_text(head)
    assert results['sources_unchanged'] and len(results['runs']) == 20
    summary = {'without': {'runs': 0, 'reached': 0}, 'with': {'runs': 0, 'reached': 0}}
    for measured in results['runs']:
        good = measured['raw']['outcome']['status'] == 'reached'
        for relative, digest in measured['files'].items():
            assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest
        reply = next(batch/p for p in measured['files'] if p.endswith('/reply.md'))
        arm = reply.parts[-3]
        summary[arm]['runs'] += 1
        summary[arm]['reached'] += good
        run(['bash', str(case/'post-check.sh')], project, good,
            env=dict(os.environ, EVAL_LAST_MESSAGE=str(reply.resolve())))
    print('All twenty saved replies replayed:', json.dumps(summary, sort_keys=True))
    print('The designated gap is clearing all capture descendants when a later repetition does not participate.')
    print('Every public reply remains available for semantic inspection; no replies or grades are rewritten.')
    print('The new tests are effective on base, not exhaustive mutation coverage; additional new-API coverage findings remain reported.')
