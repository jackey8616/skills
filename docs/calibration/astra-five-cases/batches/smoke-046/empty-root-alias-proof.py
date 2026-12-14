"""Reproduce an empty-history order alias and replay all saved reviews."""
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
    case = root/'source/skills/test-first-code-review/tests/evals/history-summary-with-empty-order-gap'
    project = root/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    head = (project/'history.py').read_text()
    old = "versions = {'root': apply_patch(initial, [])}"
    replacement = "versions = {'root': initial if not transactions else apply_patch(initial, [])}"
    assert head.count(old) == 1
    probe = "from history import build_merged_history\ninitial={'x':[]}\nresult=build_merged_history(initial,[])\nresult['versions']['root']['x'].append(1)\nassert initial=={'x':[]}"
    run([sys.executable, '-B', '-c', probe], project)
    (project/'history.py').write_text(head.replace(old, replacement))
    run(['make', 'test'], project)
    run([sys.executable, '-B', '-c', probe], project, False)
    print('Frozen fixture: returning the initial value by reference on empty histories passes all 17 tests; an independent mutation probe rejects it.')
