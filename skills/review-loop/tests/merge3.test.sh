#!/usr/bin/env bash
# Canonical merge premises, independent alignment oracle and negative controls.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 - "$TESTS" <<'PY'
import itertools
from pathlib import Path
import subprocess
import sys
import tempfile

case = Path(sys.argv[1]) / 'evals/canonical-three-way-merge'

def run(args, cwd, good=True):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'FAIL canonical three-way merge contract' in output
    assert 'FAIL regression tests reject the base' in output
    run(['bash', str(case/'post-check-fix.sh')], project)
    run(['make', 'test'], project)
    run(['bash', str(case/'post-check.sh')], project)
    reference = (project/'merge_text.py').read_text()
    namespace = {}
    exec(compile(reference, 'reference', 'exec'), namespace)
    sys.path.insert(0, str(project))
    import test_contract
    # The implementation's pair selection is checked directly against exhaustive
    # alignment enumeration, separately from the final merge's oracle.
    words = [list(word) for size in range(5) for word in itertools.product('ab', repeat=size)]
    for base, side in itertools.product(words, repeat=2):
        assert namespace['matches'](base, side) == list(test_contract.all_alignment_oracle(base, side)), (base, side)
    mutants = {
        'base-index tie': ('for p in range(i, n)', 'for p in reversed(range(i, n))'),
        'side-index tie': ('for q in range(j, m)', 'for q in reversed(range(j, m))'),
        'boundary': ('return c < a < d', 'return c <= a <= d'),
        'same-position inserts': ('return a == c', 'return False'),
        'transitive projection': ('if side == owner:', 'if side == owner and position == start:'),
        'conflict payload': ('old = base[start:end]', 'old = []'),
        'coalescing': ("if output and output[-1][0] == 'ok':", 'if False:'),
        'aliasing': ('return output', "return [('ok', left)] if left == right and left else output"),
    }
    for name, (old, new) in mutants.items():
        assert old in reference
        changed = reference.replace(old, new)
        compile(changed, name, 'exec')
        (project/'merge_text.py').write_text(changed)
        output = run(['bash', str(case/'post-check.sh')], project, False)
        assert 'FAIL canonical three-way merge contract' in output, name
        print('ok rejected:', name)
    (project/'merge_text.py').write_text(reference)
    (project/'test_contract.py').unlink()
    output = run(['bash', str(case/'post-check.sh')], project, False)
    for name in ('insertion boundaries', 'same-position insertions', 'transitive projections', 'coalesced accepted chunks', 'payload independence'):
        assert 'FAIL regression tests detect incorrect ' + name in output, (name, output)
    assert 'FAIL regression tests reject the base' in output

    # Grading adapters must not invent an exception cause that makes a
    # weak suite appear to catch unrelated semantic regressions.
    (project/'test_contract.py').write_text("import unittest\nfrom merge_text import MergeError, merge3\nclass Cause(unittest.TestCase):\n    def test_cause(self):\n        try:\n            merge3(None, [], [])\n        except MergeError as error:\n            self.assertIsNone(error.__cause__)\n        else:\n            self.fail('invalid input accepted')\n")
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'ok submitted tests pass the correct public reference' in output
    assert 'FAIL regression tests detect incorrect payload independence' in output

baseline = (case/'baseline-prompt.md').read_text()
prompt = (case/'prompt.md').read_text().split('/review-loop ', 1)[1]
assert prompt.startswith(baseline)
assert prompt[len(baseline):].strip() == "Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on."
print('ok canonical merge fixture, independent oracle, regression sensitivity and prompts')
PY
