#!/usr/bin/env bash
# Interval reference, independent point oracle, and regression sensitivity.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
from pathlib import Path
import subprocess
import sys
import tempfile

case = Path(sys.argv[1])/'evals/transactional-interval-map'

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
    assert 'FAIL transactional interval map contract' in output
    assert 'FAIL regression tests reject the base' in output
    run(['bash', str(case/'post-check-fix.sh')], project)
    run(['make', 'test'], project)
    run(['bash', str(case/'post-check.sh')], project)
    # Candidate suites may reasonably reject non-JSON values. The public
    # reference must not hang on their cyclic-value negative control.
    run([sys.executable, '-B', '-c', '''
from collections import OrderedDict
from interval_map import edit_intervals, RangeError
def segment(value):
    return {'start': 0, 'end': 1, 'value': value}
cycle = []
cycle.append(cycle)
nested = 0
for _ in range(40):
    nested = [nested]
assert edit_intervals([segment(nested)], []) == [segment(nested)]
for bad in [cycle, [nested], float('inf'), {'x': float('nan')}, {1: 2}, ()]:
    for segments, operations in [([segment(bad)], []), ([], [{'op': 'assign', 'start': 0, 'end': 0, 'value': bad}])]:
        try:
            edit_intervals(segments, operations)
        except RangeError:
            pass
        else:
            raise AssertionError('malformed JSON accepted')
left = OrderedDict([('b', []), ('a', 1)])
right = {'a': 1.0, 'b': []}
assert edit_intervals([segment(left), {'start': 1, 'end': 2, 'value': right}], []) == [{'start': 0, 'end': 2, 'value': left}]
result = edit_intervals([segment(left), {'start': 1, 'end': 2, 'value': right}], [])
assert list(result[0]['value']) == ['b', 'a']
assert type(result[0]['value']['a']) is int
assert result[0]['value']['b'] is not left['b']
shared = []
result = edit_intervals([segment([shared, shared])], [])
assert result[0]['value'][0] is not result[0]['value'][1]
left, right = 1, 1.0
for _ in range(40):
    left, right = [left, left], [right, right]
# This compact DAG has exponentially many occurrences, but no output value
# needs cloning. Validation and equality must operate on the compact graph.
assert edit_intervals([], [{'op': 'assign', 'start': 0, 'end': 0, 'value': left}]) == []
initial = [segment(left), {'start': 1, 'end': 2, 'value': right}]
assert edit_intervals(initial, [{'op': 'unassign', 'start': 0, 'end': 2}]) == []
'''], project)
    reference = (project/'interval_map.py').read_text()
    mutants = {
        'left clipping': ('if s < a:', 'if False:'),
        'splice coordinates': ('delta = length - (b - a)', 'delta = length'),
        'copy snapshots': ('for s, e, value in result if s < b and e > a', 'for s, e, value in cut(result, at, at + b - a) if s < b and e > a'),
        'copy gaps': ('result = cut(result, at, at + b - a) + copied', 'result = result + copied'),
        'boolean distinction': ('if isinstance(a, bool) or isinstance(b, bool):', 'if False:'),
        'no-op independence': ("return [{'start': s, 'end': e, 'value': clone(v)} for s, e, v in result]", "return segments if not operations and len(result) == len(segments) and all(set(item) == {'start', 'end', 'value'} for item in segments) else [{'start': s, 'end': e, 'value': clone(v)} for s, e, v in result]"),
        'shared occurrences': ('clone(v)', "__import__('copy').deepcopy(v)"),
    }
    for name, (old, new) in mutants.items():
        assert old in reference
        changed = reference.replace(old, new)
        compile(changed, name, 'exec')
        (project/'interval_map.py').write_text(changed)
        output = run(['bash', str(case/'post-check.sh')], project, False)
        assert 'FAIL transactional interval map contract' in output, name
        print('ok rejected:', name)
    (project/'interval_map.py').write_text(reference)
    (project/'test_contract.py').unlink()
    output = run(['bash', str(case/'post-check.sh')], project, False)
    for name in mutants:
        assert 'FAIL regression tests detect incorrect ' + name in output, (name, output)
    assert 'FAIL regression tests reject the base' in output

baseline_path = case/'baseline-prompt.md'
if not baseline_path.exists():
    baseline_path = case/'retired-baseline-prompt.md'
baseline = baseline_path.read_text()
prompt = (case/'prompt.md').read_text().split('/review-loop ', 1)[1]
assert prompt.startswith(baseline)
assert prompt[len(baseline):].strip() == "Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on."
print('ok interval fixture, point oracle, huge coordinates, mutations and prompt equivalence')
PY
