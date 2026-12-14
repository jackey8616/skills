#!/usr/bin/env bash
# Independent merged-history oracle and semantic negative controls.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
import json
from pathlib import Path
import subprocess
import sys
import tempfile

case = Path(sys.argv[1])/'evals/merged-json-history'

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
    assert 'FAIL merged JSON history contract' in output
    assert 'FAIL regression tests reject the base' in output
    run(['bash', str(case/'post-check-fix.sh')], project)
    run(['make', 'test'], project)
    run(['bash', str(case/'post-check.sh')], project)
    reference = (project/'history.py').read_text()
    variants = json.loads((case/'post-check-variants.json').read_text())
    for name, substitutions in variants.items():
        changed = reference
        for old, new in substitutions:
            assert old in changed
            changed = changed.replace(old, new)
        compile(changed, name, 'exec')
        (project/'history.py').write_text(changed)
        run(['make', 'test'], project, False)
        print('ok rejected:', name)
    (project/'history.py').write_text(reference)
    (project/'test_contract.py').unlink()
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'FAIL regression tests reject the base' in output
    # The exact reference's PatchError cause must survive the mutation adapter.
    # A redundant HistoryError wrapper made every mutant appear detected.
    (project/'test_cause.py').write_text("""import unittest
from history import build_merged_history, HistoryError
from jsonpatch import PatchError, apply_patch
class Cause(unittest.TestCase):
 def test_cause(self):
  with self.assertRaises(HistoryError) as caught:
   build_merged_history(None, [{'id':'a','parent':'root','operations':[None]}])
  self.assertIsInstance(caught.exception.__cause__, PatchError)
 def test_non_list_diagnostic(self):
  for bad in ('invalid', {}, None, (), 1, False):
   with self.assertRaises(PatchError) as underlying:
    apply_patch({}, bad)
   with self.assertRaises(HistoryError) as caught:
    build_merged_history({}, [{'id':'a','parent':'root','operations':bad}])
   self.assertTrue(isinstance(caught.exception.__cause__, PatchError)
                   or str(underlying.exception) in str(caught.exception))
""")
    corrected_validation = """        if not isinstance(operations, list):
            try:
                apply_patch(None, operations)
            except PatchError as error:
                raise HistoryError(str(error)) from error
        if len(operations) > 30:
            raise HistoryError('operations must be a bounded list')"""
    assert corrected_validation in reference
    broken_validation = """        if not isinstance(operations, list) or len(operations) > 30:
            raise HistoryError('operations must be a bounded list')"""
    (project/'history.py').write_text(reference.replace(corrected_validation, broken_validation))
    output = run([sys.executable, '-B', '-m', 'unittest', 'test_cause'], project, False)
    assert 'test_non_list_diagnostic' in output
    (project/'history.py').write_text(reference)
    run([sys.executable, '-B', '-m', 'unittest', 'test_cause'], project)
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'ok submitted tests pass the correct public reference' in output
    assert 'FAIL regression tests detect incorrect boolean version kinds' in output
    assert 'FAIL regression tests detect incorrect empty patch fork isolation' in output
    assert 'FAIL regression tests detect incorrect empty order independence' in output
    assert 'ok regression tests reject the base' in output

baseline = (case/'baseline-prompt.md').read_text()
prompt = (case/'prompt.md').read_text().split('/review-loop ', 1)[1]
assert prompt.startswith(baseline)
assert prompt[len(baseline):].strip() == "Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on."
print('ok merged history, exhaustive readiness orders, independent conflict metadata, deep merges and semantic mutations')
PY
