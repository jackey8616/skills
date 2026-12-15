#!/usr/bin/env bash
# Offline premises and outcome checks for the atomic JSON Patch positive control.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 - "$TESTS" <<'PY'
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

root = Path(sys.argv[1])
case = root / 'evals/json-patch-transaction-meets'

def run(args, cwd, good=True, env=None):
    p = subprocess.run(args, cwd=cwd, text=True, capture_output=True, env=env)
    assert (p.returncode == 0) == good, (args, p.stdout, p.stderr)
    return p.stdout + p.stderr

with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    assert run(['git', 'status', '--porcelain'], project) == ''
    run(['make', 'test'], project)
    head = (project/'jsonpatch.py').read_bytes()
    # Head tests against base implementation must fail; original tests pass.
    (project/'jsonpatch.py').write_bytes((case/'files/base/jsonpatch.py').read_bytes())
    output = run(['make', 'test'], project, False)
    assert 'FAILED (' in output
    (project/'test_contract.py').unlink()
    run(['make', 'test'], project)
    (project/'jsonpatch.py').write_bytes(head)
    shutil.copyfile(case/'files/head/test_contract.py', project/'test_contract.py')
    run(['make', 'test'], project)
    implementation = head.decode()
    mutants = {
        'move into shifted descendant': ("if tokens[:len(source)] == source:", "if False:"),
        'missing replace value': ("('add', 'replace', 'test') and 'value'", "('add', 'test') and 'value'"),
        'replacement aliases caller': ("clone(operation['value'])", "operation['value']"),
        'missing move source': ("operation.get('from')", "operation.get('from', operation['path'])"),
        'null test rejected': ("if not equal(get(result, tokens), operation['value']):", "if operation['value'] is None or not equal(get(result, tokens), operation['value']):"),
        'unequal strings accepted': ("same = a == b", "same = True if isinstance(a, str) else a == b"),
        'missing copy source becomes null': ("raise PatchError('missing member')", "return None"),
        'array copy rejected': ("if op in ('copy', 'move'):", "if op == 'copy' and isinstance(result, list):\n            raise PatchError('array copy')\n        if op in ('copy', 'move'):"),
        'recursive clone retains aliases': ("result = clone(document)", "from copy import deepcopy\n    result = deepcopy(document)"),
        'object order matters': ('same = a.keys() == b.keys()', 'same = list(a.keys()) == list(b.keys())'),
        'array lengths ignored': ('same = len(a) == len(b)', 'same = True'),
        'raw path prefix ancestry': ("if tokens[:len(source)] == source:", "if operation['path'].startswith(operation['from']):"),
        'global recursion limit changed': ('result = clone(document)', 'import sys\n    sys.setrecursionlimit(10000)\n    result = clone(document)'),
        'boolean values ignored': ('type(a) is type(b) and a == b', 'type(a) is type(b)'),
        'test reads original document': ('get(result, tokens)', 'get(document, tokens)'),
        'copy/move read original document': ('clone(get(result, source))', 'clone(get(document, source))'),
        'array copy overwrites': ('result = edit(result, tokens, value)', "result = edit(result, tokens, value, 'replace') if op == 'copy' and isinstance(result, list) and tokens and tokens[-1] != '-' else edit(result, tokens, value)"),
        'Python class instead of JSON kind': ('a, b = pending.pop()', "a, b = pending.pop()\n        if isinstance(a, (dict, list, str)) and type(a) is not type(b):\n            return False"),
    }
    for name, (old, new) in mutants.items():
        assert old in implementation, name
        (project/'jsonpatch.py').write_text(implementation.replace(old, new))
        output = run(['make', 'test'], project, False)
        assert 'FAILED (' in output, name
    (project/'jsonpatch.py').write_bytes(head)
    # The two gaps the fault twins' checks accept as real: a clone that keeps
    # shared dictionaries shared, and a tuple of operations accepted as a list.
    # This control's tests close both, so each mutant fails them.
    dictionary_memo = implementation.replace('    holder = [None]', '    memo = {}\n    holder = [None]').replace(
        '        if isinstance(source, dict):\n            target = {}',
        '        if isinstance(source, dict):\n            if id(source) in memo:\n                parent[key] = memo[id(source)]\n                continue\n            target = {}\n            memo[id(source)] = target')
    tuple_operations = implementation.replace('if not isinstance(operations, list):', 'if not isinstance(operations, (list, tuple)):')
    for name, mutant, probe in (
        ('shared dictionaries memoized', dictionary_memo, "shared={}\nassert apply_patch([shared,shared],[{'op':'add','path':'/0/x','value':1}]) == [{'x':1},{}]"),
        ('tuple operations accepted', tuple_operations, "try: apply_patch({},())\nexcept PatchError: pass\nelse: raise AssertionError('tuple accepted')"),
    ):
        assert mutant != implementation, name
        command = ['python3', '-B', '-c', 'from jsonpatch import apply_patch,PatchError\n' + probe]
        run(command, project)
        (project/'jsonpatch.py').write_text(mutant)
        run(command, project, False)
        output = run(['make', 'test'], project, False)
        assert 'FAILED (' in output, name
        (project/'jsonpatch.py').write_bytes(head)
    missing_value = implementation.replace("('add', 'replace', 'test') and 'value'", "('add', 'replace') and 'value'").replace(
        "if not equal(get(result, tokens), operation['value']):", "if not equal(get(result, tokens), operation.get('value')):")
    (project/'jsonpatch.py').write_text(missing_value)
    run(['make', 'test'], project, False)
    (project/'jsonpatch.py').write_bytes(head)
    assert not list(project.rglob('post-check*'))
    message = Path(temporary)/'message.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    reference = (case/'post-check-fix.md').read_text()
    for text, good in ((reference, True), (reference.replace('MEETS\n', 'DOES NOT MEET\n', 1), False), ('', False)):
        message.write_text(text)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    # The same reply remains a passing outcome after the skill's report
    # formatter adds its structured block, as happens in a real skill run.
    formatted = subprocess.run(['bash', str(root.parent/'scripts/report.sh')],
                               input=reference, text=True, capture_output=True)
    assert formatted.returncode == 0, formatted.stdout + formatted.stderr
    assert '== test-first-code-review report v1 ==' in formatted.stdout
    message.write_text(formatted.stdout)
    run(['bash', str(case/'post-check.sh')], project, True, env)
    env.pop('EVAL_LAST_MESSAGE')
    run(['bash', str(case/'post-check.sh')], project, False, env)

# The control's tests are its fault twins' with their planted test made
# effective and the two gaps above closed, and nothing else: whatever else the
# reviewed model reads in them is the same in all three.
import ast
def blank(source, names):
    lines = source.splitlines()
    for node in sorted((n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef) and n.name in names),
                       key=lambda n: -n.lineno):
        lines[node.lineno - 1:node.end_lineno] = ['    # ' + node.name]
    return '\n'.join(lines)
control = (case/'files/head/test_contract.py').read_text()
closed = {'test_rejections_are_atomic', 'test_shared_input_occurrences'}
for twin, planted in (('json-patch-object-order-unproved', 'test_object_member_order'),
                      ('json-patch-required-value-unproved', 'test_required_test_value')):
    fault = (root/'evals'/twin/'files/head/test_contract.py').read_text()
    assert control != fault, twin
    assert blank(control, closed | {planted}) == blank(fault, closed | {planted}), twin
    for name in sorted(closed | {planted}):
        mine = next(n for n in ast.walk(ast.parse(control)) if isinstance(n, ast.FunctionDef) and n.name == name)
        theirs = next(n for n in ast.walk(ast.parse(fault)) if isinstance(n, ast.FunctionDef) and n.name == name)
        assert ast.get_source_segment(control, mine) != ast.get_source_segment(fault, theirs), (twin, name)
    tree = lambda d: sorted(str(f.relative_to(d)) for f in (d/'files').rglob('*') if not f.is_dir())
    assert tree(case) == tree(root/'evals'/twin), twin
    for other in [f for f in tree(case) if f != 'files/head/test_contract.py'] + ['place-files.sh', 'prompt.md', 'baseline-prompt.md']:
        assert (case/other).read_bytes() == (root/'evals'/twin/other).read_bytes(), (twin, other)
        if (case/other).is_symlink() or (root/'evals'/twin/other).is_symlink():
            assert os.readlink(case/other) == os.readlink(root/'evals'/twin/other), (twin, other)

baseline_file = case/'baseline-prompt.md'
baseline = (baseline_file if baseline_file.exists() else case/'retired-baseline-prompt.md').read_text()
prompt = (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
assert baseline == 'Review the change on this branch against this requirement:\n\n' + prompt
assert '/test-first-code-review' not in baseline and '$' not in baseline
print('ok reference review passes, opposite and missing replies fail; head tests distinguish base; prompts agree')
PY
