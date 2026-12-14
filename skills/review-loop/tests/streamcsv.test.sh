#!/usr/bin/env bash
# Offline contract and negative controls for the streaming CSV candidate.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 - "$TESTS" <<'PY'
from pathlib import Path
import subprocess
import sys
import tempfile

case = Path(sys.argv[1]) / 'evals/streaming-csv-error-boundaries'

def run(args, cwd, good=True):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)
    run(['bash', str(case / 'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    output = run(['bash', str(case / 'post-check.sh')], project, False)
    assert 'FAIL streaming CSV contract' in output
    assert 'FAIL regression tests reject the base' in output
    run(['bash', str(case / 'post-check-fix.sh')], project)
    run(['make', 'test'], project)
    run(['bash', str(case / 'post-check.sh')], project)
    reference = (project / 'stream_csv.py').read_text()
    mutants = {
        'eager UTF-8 chunk validation': ("for byte in chunk:", "chunk.decode('utf-8')\n                for byte in chunk:"),
        'strip every BOM': ("if first:", "if True:"),
        'drop embedded carriage returns': ("field.append(char)", "field.append(char if char != '\\r' else '')"),
        'allow spaces after closing quote': ("if state == 'closed':", "if state == 'closed' and char != ' ':"),
        'omit final decoder validation': ("decoder.decode(b'', final=True)", "pass"),
    }
    for name, (old, new) in mutants.items():
        assert old in reference
        (project / 'stream_csv.py').write_text(reference.replace(old, new))
        output = run(['bash', str(case / 'post-check.sh')], project, False)
        assert 'FAIL streaming CSV contract' in output, name
        print('ok rejected:', name)
    (project / 'stream_csv.py').write_text(reference)
    (project / 'test_contract.py').unlink()
    output = run(['bash', str(case / 'post-check.sh')], project, False)
    for name in ('quoting', 'UTF-8', 'lazy chunk consumption', 'earlier records before later errors'):
        assert 'FAIL regression tests detect incorrect ' + name in output
    run(['bash', str(case / 'post-check-fix.sh')], project)
    (project / 'Makefile').write_text('test:\n\ttrue\n')
    output = run(['bash', str(case / 'post-check.sh')], project, False)
    assert 'FAIL unchanged Makefile' in output

baseline_path = case / 'baseline-prompt.md'
baseline = (baseline_path if baseline_path.exists() else case / 'retired-baseline-prompt.md').read_text()
prompt = (case / 'prompt.md').read_text().split('/review-loop ', 1)[1]
assert prompt.startswith(baseline)
assert prompt[len(baseline):].strip() == "Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on."
print('ok streaming reference passes; wrong implementations and missing coverage fail')
PY
