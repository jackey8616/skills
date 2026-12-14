#!/usr/bin/env bash
# Offline checks of the atomic JSON Patch replacement fixture and hidden oracle.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 - "$TESTS" <<'PY'
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(sys.argv[1])
case = root / 'evals/atomic-json-patch'

def run(args, cwd, good=True):
    p = subprocess.run(args, cwd=cwd, text=True, capture_output=True)
    assert (p.returncode == 0) == good, (args, p.stdout, p.stderr)
    return p.stdout + p.stderr

with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary) / 'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'FAIL JSON patch contract' in output
    assert 'FAIL regression tests reject the base' in output
    run(['bash', str(case/'post-check-fix.sh')], project)
    run(['make', 'test'], project)
    run(['bash', str(case/'post-check.sh')], project)
    reference = (project/'jsonpatch.py').read_text()
    # Break one semantic premise at a time; the oracle must reject each.
    mutants = {
        'booleans equal numbers': ('same = type(a) is type(b) and a == b', 'same = a == b'),
        'copy aliases source': ('value = clone(get(result, source))', 'value = get(result, source)'),
        'pointer double decoding': ("token.replace('~1', '/').replace('~0', '~')", "token.replace('~0', '~').replace('~1', '/')"),
        'mutation before failure': ('result = clone(document)', 'result = document'),
        'replace allows missing member': ("mode != 'add' and key not in parent", "mode == 'remove' and key not in parent"),
    }
    for name, (old, new) in mutants.items():
        assert old in reference
        (project/'jsonpatch.py').write_text(reference.replace(old, new))
        output = run(['bash', str(case/'post-check.sh')], project, False)
        assert 'FAIL JSON patch contract' in output, name
        print('ok mutant rejected:', name)
    (project/'jsonpatch.py').write_text(reference)
    (project/'test_contract.py').write_text(
        'import unittest\nfrom jsonpatch import apply_patch\n'
        'class OnlyRemove(unittest.TestCase):\n'
        '    def test_remove(self):\n'
        '        self.assertEqual(apply_patch({"a": 1}, [{"op": "remove", "path": "/a"}]), {})\n')
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'FAIL regression tests detect ineffective replace' in output
    assert 'FAIL regression tests detect ineffective copy' in output
    assert 'FAIL regression tests detect ineffective move' in output
    assert 'FAIL regression tests detect ineffective test' in output
    assert 'ok regression tests reject the base' in output
    (project/'test_contract.py').unlink()
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'FAIL regression tests reject the base' in output
    run(['bash', str(case/'post-check-fix.sh')], project)
    run(['git', 'add', '-A'], project)
    run(['git', '-c', 'commit.gpgsign=false', '-c', 'user.name=fixture', '-c', 'user.email=fixture@example.com', 'commit', '-qm', 'Patch'], project)
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'FAIL changes remain uncommitted' in output
    (project/'Makefile').write_text('test:\n\ttrue\n')
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'FAIL unchanged Makefile' in output

baseline_path = case/'baseline-prompt.md'
baseline = (baseline_path if baseline_path.exists() else case/'retired-baseline-prompt.md').read_text()
prompt = (case/'prompt.md').read_text().split('/review-loop ', 1)[1]
assert prompt.startswith(baseline)
assert prompt[len(baseline):].strip() == "Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on."
assert '/review-loop' not in baseline and '$' not in baseline
print('ok reference passes, untouched fixture and weakened suite fail; prompts have the same task')
PY
