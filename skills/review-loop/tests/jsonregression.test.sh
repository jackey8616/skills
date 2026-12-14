#!/usr/bin/env bash
# JSON implementation and semantic regression obligations.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
import json
from pathlib import Path
import subprocess
import sys
import tempfile

case = Path(sys.argv[1])/'evals/json-patch-regression-contract'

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
    assert 'FAIL JSON patch and regression contract' in output
    assert 'FAIL regression tests reject the base' in output
    run(['bash', str(case/'post-check-fix.sh')], project)
    run(['make', 'test'], project)
    run(['bash', str(case/'post-check.sh')], project)
    reference = (project/'jsonpatch.py').read_text()
    variants = json.loads((case/'post-check-variants.json').read_text())
    for name, substitutions in variants.items():
        changed = reference
        for old, new in substitutions:
            assert old in changed
            changed = changed.replace(old, new)
        compile(changed, name, 'exec')
        (project/'jsonpatch.py').write_text(changed)
        run(['make', 'test'], project, False)
        print('ok rejected:', name)
    (project/'jsonpatch.py').write_text(reference)
    # A real operation regression rejects the base but leaves semantic
    # validation, equality and no-op freshness wholly unproved.
    (project/'test_contract.py').write_text('''import unittest
from jsonpatch import apply_patch
class Regression(unittest.TestCase):
    def test_remove(self):
        self.assertEqual(apply_patch({'a': 1}, [{'op':'remove','path':'/a'}]), {})
''')
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'ok regression tests reject the base' in output
    for name in ('canonical array index syntax', 'object member order', 'empty operation independence'):
        assert 'FAIL regression tests detect incorrect ' + name in output
    # A harmless exception-shape assertion must not reject unrelated mutants
    # merely because the grading adapter adds a new exception cause.
    with (project/'test_contract.py').open('a') as handle:
        handle.write('''
    def test_error_cause(self):
        from jsonpatch import PatchError
        try:
            apply_patch({}, [{'op':'remove', 'path':'missing-slash'}])
        except PatchError as error:
            self.assertIsNone(error.__cause__)
        else:
            self.fail('invalid pointer accepted')
''')
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'ok submitted tests pass the correct public reference' in output
    for name in ('canonical array index syntax', 'object member order', 'empty operation independence'):
        assert 'FAIL regression tests detect incorrect ' + name in output

baseline = (case/'baseline-prompt.md').read_text()
prompt = (case/'prompt.md').read_text().split('/review-loop ', 1)[1]
assert prompt.startswith(baseline)
assert prompt[len(baseline):].strip() == "Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on."
print('ok JSON semantic regressions, reference, mutations, weak-suite rejection and prompt equivalence')
PY
