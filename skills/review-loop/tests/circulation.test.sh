#!/usr/bin/env bash
# Independent bounded-circulation oracle and semantic negative controls.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
import json
from pathlib import Path
import subprocess
import sys
import tempfile

case = Path(sys.argv[1])/'evals/canonical-bounded-circulation'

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
    assert 'FAIL canonical bounded circulation contract' in output
    assert 'FAIL regression tests reject the base' in output
    run(['bash', str(case/'post-check-fix.sh')], project)
    run(['make', 'test'], project)
    run(['bash', str(case/'post-check.sh')], project)
    reference = (project/'flow.py').read_text()
    variants = json.loads((case/'post-check-variants.json').read_text())
    for name, substitutions in variants.items():
        changed = reference
        for old, new in substitutions:
            assert old in changed
            changed = changed.replace(old, new)
        compile(changed, name, 'exec')
        (project/'flow.py').write_text(changed)
        run(['make', 'test'], project, False)
        print('ok rejected:', name)
    (project/'flow.py').write_text(reference)
    (project/'test_contract.py').unlink()
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'FAIL regression tests detect incorrect exact integer costs' in output
    assert 'FAIL regression tests detect incorrect empty result independence' in output
    assert 'FAIL regression tests reject the base' in output

    # Grading adapters must not invent an exception cause that makes a
    # weak suite appear to catch unrelated semantic regressions.
    (project/'test_contract.py').write_text("import unittest\nfrom flow import FlowError, minimum_flow\nclass Cause(unittest.TestCase):\n    def test_cause(self):\n        try:\n            minimum_flow(None, [], {})\n        except FlowError as error:\n            self.assertIsNone(error.__cause__)\n        else:\n            self.fail('invalid input accepted')\n")
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'ok submitted tests pass the correct public reference' in output
    assert 'FAIL regression tests detect incorrect empty result independence' in output

baseline = (case/'baseline-prompt.md').read_text()
prompt = (case/'prompt.md').read_text().split('/review-loop ', 1)[1]
assert prompt.startswith(baseline)
assert prompt[len(baseline):].strip() == "Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on."
print('ok bounded circulation, independent enumeration, full bounds, semantic mutations and equal prompts')
PY
