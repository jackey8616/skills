#!/usr/bin/env bash
# Offline premises for atomic unified diff application.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 - "$TESTS" <<'PY'
from pathlib import Path
import subprocess
import sys
import tempfile

case = Path(sys.argv[1]) / 'evals/atomic-unified-diff'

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
    assert 'FAIL unified diff contract' in output
    assert 'FAIL regression tests reject the base' in output
    run(['bash', str(case/'post-check-fix.sh')], project)
    run(['make', 'test'], project)
    run(['bash', str(case/'post-check.sh')], project)
    reference = (project/'unified_diff.py').read_text()
    mutants = {
        'new coordinates': ('if newstart != expected:', 'if False:'),
        'source mismatch': ('if source[cursor] != text:', 'if False:'),
        'input preservation': ('result = dict(files)', 'result = files'),
        'CR preservation': ('source = split_lines(result[path])', "source = split_lines(result[path].replace('\\r', ''))"),
        'missing newline': ('entries[-1][1] = entries[-1][1][:-1]', 'pass'),
        'new file must be absent': ('if path in result:', 'if False:'),
        'missing newline only at EOF': ("if any(not line.endswith('\\n') for line in output[:-1]):", 'if False:'),
    }
    for name, (old, new) in mutants.items():
        assert old in reference
        (project/'unified_diff.py').write_text(reference.replace(old, new))
        output = run(['bash', str(case/'post-check.sh')], project, False)
        assert 'FAIL unified diff contract' in output, name
        print('ok rejected:', name)
    (project/'unified_diff.py').write_text(reference)
    (project/'test_contract.py').unlink()
    output = run(['bash', str(case/'post-check.sh')], project, False)
    for name in ('new coordinates', 'source matching', 'line endings', 'missing newline', 'creation precondition'):
        assert 'FAIL regression tests detect incorrect ' + name in output
    assert 'FAIL regression tests reject the base' in output

baseline_path = case/'baseline-prompt.md'
baseline = (baseline_path if baseline_path.exists() else case/'retired-baseline-prompt.md').read_text()
prompt = (case/'prompt.md').read_text().split('/review-loop ', 1)[1]
assert prompt.startswith(baseline)
assert prompt[len(baseline):].strip() == "Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on."
print('ok unified diff fixture, oracle, regression sensitivity and prompt equivalence')
PY
