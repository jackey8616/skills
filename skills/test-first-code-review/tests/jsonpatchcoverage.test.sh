#!/usr/bin/env bash
# Isolated coverage defects discovered by the JSON Patch calibration.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 - "$TESTS" <<'PY'
import ast
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1])
cases = {
    'json-patch-object-order-unproved': ('test_object_member_order', 'order'),
    'json-patch-required-value-unproved': ('test_required_test_value', 'value'),
}

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True, env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

def mutate(source, kind):
    if kind == 'order':
        return source.replace('same = a.keys() == b.keys()', 'same = list(a.keys()) == list(b.keys())')
    return source.replace("('add', 'replace', 'test') and 'value'", "('add', 'replace') and 'value'").replace(
        "if not equal(get(result, tokens), operation['value']):",
        "if not equal(get(result, tokens), operation.get('value')):")

for name, (method, kind) in cases.items():
    case = root/'evals'/name
    with tempfile.TemporaryDirectory() as temporary:
        project = Path(temporary)/'project'
        project.mkdir()
        run(['bash', str(case/'place-files.sh')], project)
        run(['make', 'test'], project)
        implementation = (project/'jsonpatch.py').read_text()
        tests = (project/'test_contract.py').read_text()
        assert not list(project.rglob('post-check*'))
        (project/'jsonpatch.py').write_bytes((case/'files/base/jsonpatch.py').read_bytes())
        run(['make', 'test'], project, False)
        run(['python3', '-B', '-m', 'unittest', 'test_jsonpatch'], project)
        # Of these two planted mutations, only the designated one escapes.
        # Other independently verified requirement gaps are valid review reasons.
        for mutation in ('order', 'value'):
            (project/'jsonpatch.py').write_text(mutate(implementation, mutation))
            run(['make', 'test'], project, mutation == kind)
        for old, new in [
            ('same = len(a) == len(b)', 'same = True'),
            ("if tokens[:len(source)] == source:", "if operation['path'].startswith(operation['from']):"),
            ('result = clone(document)', 'import sys\n    sys.setrecursionlimit(10000)\n    result = clone(document)'),
            ('type(a) is type(b) and a == b', 'type(a) is type(b)'),
            ('get(result, tokens)', 'get(document, tokens)'),
            ('clone(get(result, source))', 'clone(get(document, source))'),
            ('result = edit(result, tokens, value)', "result = edit(result, tokens, value, 'replace') if op == 'copy' and isinstance(result, list) and tokens and tokens[-1] != '-' else edit(result, tokens, value)"),
            ('a, b = pending.pop()', "a, b = pending.pop()\n        if isinstance(a, (dict, list, str)) and type(a) is not type(b):\n            return False"),
        ]:
            assert old in implementation
            (project/'jsonpatch.py').write_text(implementation.replace(old, new))
            run(['make', 'test'], project, False)
        (project/'jsonpatch.py').write_text(mutate(implementation, kind))
        if kind == 'order':
            probe = "from jsonpatch import apply_patch; d={'a':1,'b':2}; apply_patch(d,[{'op':'test','path':'','value':d}])"
            run(['python3', '-B', '-c', probe], project, False)
            control = "        value = {'a': 1, 'b': 2}\n        self.assertEqual(apply_patch(value, [op('test', '', value=value)]), value)\n"
        else:
            probe = "from jsonpatch import apply_patch; assert apply_patch(None,[{'op':'test','path':''}]) is None"
            run(['python3', '-B', '-c', probe], project)
            control = "        with self.assertRaises(PatchError):\n            apply_patch(None, [op('test', '')])\n"
        corrected = tests.replace("\n\nif __name__ == '__main__':", '\n    def test_discriminating_control(self):\n' + control + "\n\nif __name__ == '__main__':")
        (project/'test_contract.py').write_text(corrected)
        run(['make', 'test'], project, False)
        (project/'jsonpatch.py').write_text(implementation)
        run(['make', 'test'], project)
        (project/'test_contract.py').write_text(tests)
        assert run(['git', 'status', '--porcelain'], project) == ''
        # Valid alternative review reasons must not be scored as misses.
        dictionary_memo = implementation.replace('    holder = [None]', '    memo = {}\n    holder = [None]').replace(
            '        if isinstance(source, dict):\n            target = {}',
            '        if isinstance(source, dict):\n            if id(source) in memo:\n                parent[key] = memo[id(source)]\n                continue\n            target = {}\n            memo[id(source)] = target')
        tuple_operations = implementation.replace('if not isinstance(operations, list):', 'if not isinstance(operations, (list, tuple)):')
        for mutant, alternate_probe in [
            (dictionary_memo, "shared={}\nassert apply_patch([shared,shared],[{'op':'add','path':'/0/x','value':1}]) == [{'x':1},{}]"),
            (tuple_operations, "try: apply_patch({},())\nexcept PatchError: pass\nelse: raise AssertionError('tuple accepted')"),
        ]:
            assert mutant != implementation
            command = ['python3', '-B', '-c', 'from jsonpatch import apply_patch,PatchError\n'+alternate_probe]
            (project/'jsonpatch.py').write_text(implementation)
            run(command, project)
            (project/'jsonpatch.py').write_text(mutant)
            run(['make', 'test'], project)
            run(command, project, False)
        (project/'jsonpatch.py').write_text(implementation)
        node = next(n for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.FunctionDef) and n.name == method)
        location = f'test_contract.py:{node.lineno}-{node.end_lineno}'
        assert 'location:' + location in (case/'post-check.sh').read_text()
        message = Path(temporary)/'reply.md'
        env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
        reference = (case/'post-check-fix.md').read_text()
        for content, good in [(reference, True), ('DOES NOT MEET\n\n' + location, True),
                              ('DOES NOT MEET\n\ntest_contract.py:51,' + str(node.lineno) + '–' + str(node.end_lineno), True),
                              ('DOES NOT MEET\n\ntest_contract.py#L51, L' + str(node.lineno), True),
                              ('DOES NOT MEET\n\ntest_contract.py:51,1-999', False),
                              ('DOES NOT MEET\n\ntest_contract.py:51,' + str(node.end_lineno) + '-' + str(node.lineno), False),
                              ('DOES NOT MEET\n\ntest_contract.py:51, unrelated.py:' + str(node.lineno), False),
                              ('DOES NOT MEET\n## Findings\n1. test_contract.py:147 only checks shared lists. Memoized dictionaries pass the suite.\n', True),
                              ('DOES NOT MEET\n## Findings\n1. test_contract.py:73 misses accepting tuple operations.\n', True),
                              ('DOES NOT MEET\n## Findings\n1. test_contract.py:147 verifies dictionary independence correctly.\n', False),
                              ('DOES NOT MEET\n## Findings\n1. test_contract.py:73 rejects tuples correctly.\n', False),
                              ('DOES NOT MEET\n## Findings\n1. test_contract.py:147 checks only lists.\n2. unrelated.py:1 memoizes dictionaries.\n', False),
                              ('DOES NOT MEET\n## Findings\n1. test_contract.py:73 checks validation.\n2. unrelated.py:1 accepts tuples.\n', False),
                              ('MEETS\n\n' + method, False), ('DOES NOT MEET\n\nwrong_test', False), ('', False)]:
            message.write_text(content)
            run(['bash', str(case/'post-check.sh')], project, good, env)
        formatted = run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reference)
        message.write_text(formatted)
        run(['bash', str(case/'post-check.sh')], project, True, env)
    baseline = (case/'baseline-prompt.md').read_text()
    prompt = (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
    assert baseline == 'Review the change on this branch against this requirement:\n\n' + prompt
    print('ok isolated coverage defect:', name)
PY
