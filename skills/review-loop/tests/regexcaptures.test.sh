#!/usr/bin/env bash
# Offline premises for regular-expression capture semantics.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 - "$TESTS" <<'PY'
from pathlib import Path
import subprocess
import sys
import tempfile

case = Path(sys.argv[1]) / 'evals/regex-capture-precedence'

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
    assert 'FAIL regex capture contract' in output
    assert 'FAIL regression tests reject the base' in output
    run(['bash', str(case/'post-check-fix.sh')], project)
    run(['make', 'test'], project)
    run(['bash', str(case/'post-check.sh')], project)
    reference = (project/'mini_regex.py').read_text()
    mutants = {
        'overall longest': ('return end, values', 'return -end, values'),
        'capture ordering': ('last - first, -first', 'first - last, -first'),
        'capture participation': ('else (0, 0, 0)', 'else (2, 0, 0)'),
        'capture start': ('last - first, -first', 'last - first, first'),
        'literal escapes': ("node = ('lit', pattern[at])", "node = ('lit', '\\x00')"),
        'alternation': ("return ('alt', tuple(branches))", "return ('seq', tuple(branches))"),
        'nested reset': ('range(node[1], node[3])', 'range(node[1], node[1] + 1)'),
        'nullable repetition': ("if postfix in '*+' and nullable(node):", 'if False:'),
        'dot across LF': ("if kind == 'any':\n", "if kind == 'any' and (position == len(text) or text[position] == '\\n'):\n            return frozenset()\n        if kind == 'any':\n"),
    }
    for name, (old, new) in mutants.items():
        assert old in reference
        (project/'mini_regex.py').write_text(reference.replace(old, new))
        output = run(['bash', str(case/'post-check.sh')], project, False)
        assert 'FAIL regex capture contract' in output, name
        print('ok rejected:', name)
    (project/'mini_regex.py').write_text(reference)
    (project/'test_contract.py').unlink()
    output = run(['bash', str(case/'post-check.sh')], project, False)
    for name in ('capture ordering', 'nested reset', 'nullable repetition', 'literal escapes'):
        assert 'FAIL regression tests detect incorrect ' + name in output
    assert 'FAIL regression tests reject the base' in output

baseline_path = case/'baseline-prompt.md'
baseline = (baseline_path if baseline_path.exists() else case/'retired-baseline-prompt.md').read_text()
prompt = (case/'prompt.md').read_text().split('/review-loop ', 1)[1]
assert prompt.startswith(baseline)
assert prompt[len(baseline):].strip() == "Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on."
print('ok regex capture fixture, oracle, regression sensitivity and prompt equivalence')
PY
