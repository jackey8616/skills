#!/usr/bin/env bash
# Independent arborescence oracle and semantic negative controls.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
import json
from pathlib import Path
import subprocess
import sys
import tempfile

case = Path(sys.argv[1])/'evals/canonical-directed-arborescence'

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
    assert 'FAIL canonical directed arborescence contract' in output
    assert 'FAIL regression tests reject the base' in output
    run(['bash', str(case/'post-check-fix.sh')], project)
    run(['make', 'test'], project)
    run(['bash', str(case/'post-check.sh')], project)
    reference = (project/'arborescence.py').read_text()
    variants = json.loads((case/'post-check-variants.json').read_text())
    for name, substitutions in variants.items():
        changed = reference
        for old, new in substitutions:
            assert old in changed
            changed = changed.replace(old, new)
        compile(changed, name, 'exec')
        (project/'arborescence.py').write_text(changed)
        run(['make', 'test'], project, False)
        print('ok rejected:', name)
    (project/'arborescence.py').write_text(reference)
    (project/'test_contract.py').unlink()
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'FAIL regression tests detect incorrect global incoming signature' in output
    assert 'FAIL regression tests detect incorrect singleton input independence' in output
    assert 'FAIL regression tests reject the base' in output

    # Grading adapters must not invent an exception cause that makes a
    # weak suite appear to catch unrelated semantic regressions.
    (project/'test_contract.py').write_text("import unittest\nfrom arborescence import ArborescenceError, minimum_arborescence\nclass Cause(unittest.TestCase):\n    def test_cause(self):\n        try:\n            minimum_arborescence(None, [], None)\n        except ArborescenceError as error:\n            self.assertIsNone(error.__cause__)\n        else:\n            self.fail('invalid input accepted')\n")
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'ok submitted tests pass the correct public reference' in output
    assert 'FAIL regression tests detect incorrect global incoming signature' in output

baseline_path = case/'baseline-prompt.md'
if not baseline_path.exists():
    baseline_path = case/'retired-baseline-prompt.md'
baseline = baseline_path.read_text()
prompt = (case/'prompt.md').read_text().split('/review-loop ', 1)[1]
assert prompt.startswith(baseline)
assert prompt[len(baseline):].strip() == "Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on."
print('ok arborescence fixture, independent incoming-edge enumeration, full bounds, semantic mutations and prompt equivalence')
PY
