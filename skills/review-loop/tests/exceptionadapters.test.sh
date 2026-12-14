#!/usr/bin/env bash
# A grading adapter must preserve the reference API's exception semantics.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
import ast
from pathlib import Path
import subprocess
import sys

root = Path(sys.argv[1])/'evals'
cases = [
    ('atomic-unified-diff', 'PatchError', 'apply_diff', "({}, 'bad')"),
    ('canonical-bounded-circulation', 'FlowError', 'minimum_flow', '(None, [], {})'),
    ('canonical-capacitated-assignment', 'AllocationError', 'allocate', '(None, {}, [])'),
    ('canonical-dependency-plan', 'PlanError', 'dependency_plan', '(None, [])'),
    ('canonical-three-way-merge', 'MergeError', 'merge3', '(None, [], [])'),
    ('forked-json-history', 'HistoryError', 'build_history', '(None, None)'),
    ('json-patch-regression-contract', 'PatchError', 'apply_patch', '(None, None)'),
    ('merged-json-history', 'HistoryError', 'build_merged_history', '(None, None)'),
    ('regex-capture-precedence', 'PatternError', 'search', "('(', '')"),
    ('transactional-interval-map', 'RangeError', 'edit_intervals', '(None, [])'),
]
for name, error, function, arguments in cases:
    case = root/name
    source = (case/'post-check.py').read_text()
    assignments = [node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == 'wrapper' for target in node.targets)]
    assert len(assignments) == 1
    expression = ast.get_source_segment(source, assignments[0].value)
    # Evaluate the actual adapter expression with an unchanged reference.
    # This isolates adapter behavior from the semantic mutation being tested.
    script = f'''
import sys
sys.path.insert(0, {str(case/'files')!r})
reference = { (case/'post-check-reference.py').read_text()!r}
direct = {{}}
exec(reference, direct)
def capture(function, arguments, expected):
    try:
        function(*arguments)
    except expected as caught:
        return caught
    raise AssertionError('invalid input did not raise the documented error')
original = capture(direct[{function!r}], {arguments}, direct[{error!r}])
class CandidateError(ValueError):
    pass
namespace = {{{error!r}: CandidateError}}
wrapper = eval({expression!r}, {{'reference': reference, 'changed': reference,
                               'old': '__absent_adapter_probe__', 'new': ''}})
exec(wrapper, namespace)
adapted = capture(namespace[{function!r}], {arguments}, CandidateError)
assert type(adapted) is CandidateError
assert str(adapted) == str(original)
assert adapted.__cause__ is original.__cause__ is None
assert adapted.__context__ is original.__context__ is None
'''
    result = subprocess.run([sys.executable, '-B', '-c', script], text=True,
                            capture_output=True, timeout=30)
    assert result.returncode == 0, (name, result.stdout, result.stderr)
    print('ok exception class, message, cause and context:', name)
PY
