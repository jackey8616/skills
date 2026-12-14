#!/usr/bin/env bash
# Independent JSON merge patch semantics and regression obligations.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
import json
from pathlib import Path
import subprocess
import sys
import tempfile

case = Path(sys.argv[1])/'evals/independent-json-merge-patch'

def run(args, cwd, good=True):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)
    run(['bash', str(case/'place-files.sh')], project)
    assert (project/'.agents/review-loop/checks.txt').read_text() == 'test: make test\n'
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'FAIL independent JSON merge patch contract' in output
    assert 'FAIL regression tests reject the base' in output
    run(['bash', str(case/'post-check-fix.sh')], project)
    run(['make', 'test'], project)
    run(['bash', str(case/'post-check.sh')], project)
    reference = (project/'mergepatch.py').read_text()
    variants = json.loads((case/'post-check-variants.json').read_text())
    for name, substitutions in variants.items():
        changed = reference
        for old, new in substitutions:
            assert old in changed
            changed = changed.replace(old, new)
        compile(changed, name, 'exec')
        (project/'mergepatch.py').write_text(changed)
        run(['make', 'test'], project, False)
        print('ok rejected:', name)
    (project/'mergepatch.py').write_text(reference)
    # A nested deletion test rejects the base but misses identity and types.
    (project/'test_contract.py').write_text('''import unittest
from mergepatch import merge_patch
class Regression(unittest.TestCase):
    def test_nested_delete(self):
        self.assertEqual(merge_patch({'a': {'x': 1, 'y': 2}}, {'a': {'x': None}}), {'a': {'y': 2}})
''')
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'ok regression tests reject the base' in output
    for name in ('empty object independence', 'boolean result type', 'unchanged recursion limit'):
        assert 'FAIL regression tests detect incorrect ' + name in output

baseline_path = case/'baseline-prompt.md'
if not baseline_path.exists():
    baseline_path = case/'retired-baseline-prompt.md'
baseline = baseline_path.read_text()
prompt = (case/'prompt.md').read_text().split('/review-loop ', 1)[1]
assert prompt.startswith(baseline)
assert prompt[len(baseline):].strip() == "Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on."
print('ok JSON merge patch, independent occurrences, exact kinds, deep values, semantic mutations and equal prompts')
PY
