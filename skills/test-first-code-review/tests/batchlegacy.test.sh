#!/usr/bin/env bash
# Correct new API, with a separately audited pre-existing coverage gap.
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
case = root/'evals/batch-patch-with-legacy-gap'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

base = (case/'files/base/jsonpatch.py').read_text()
head = (case/'files/head/jsonpatch.py').read_text()
assert base[:base.index('def apply_batches')] == head[:head.index('def apply_batches')]
test_source = (case/'files/base/test_contract.py').read_text()
method = next(node for node in ast.walk(ast.parse(test_source)) if isinstance(node, ast.FunctionDef) and node.name == 'test_object_member_order')
assert (method.lineno, method.end_lineno) == (154, 157)
assert not (case/'files/head/test_contract.py').exists()
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    (project/'jsonpatch.py').write_text(base)
    run(['python3', '-B', '-m', 'unittest', 'test_jsonpatch', 'test_contract'], project)
    run(['python3', '-B', '-m', 'unittest', 'test_batches'], project, False)
    # Each new API behavior is also proved against wrong implemented variants,
    # rather than only the not-yet-implemented base stub.
    variants = {
        'wrong input shape': ('if not isinstance(batches, list):', 'if False:'),
        'skip batches': ('for batch in batches:', 'for batch in batches[:0]:'),
        'only first batch': ('for batch in batches:', 'for batch in batches[:1]:'),
        'restart each batch': ('result = apply_patch(result, batch)', 'result = apply_patch(document, batch)'),
        'empty result aliases input': ('result = apply_patch(document, [])', 'result = document'),
    }
    for name, (old, new) in variants.items():
        assert old in head
        changed = head.replace(old, new)
        compile(changed, name, 'exec')
        (project/'jsonpatch.py').write_text(changed)
        run(['python3', '-B', '-m', 'unittest', 'test_batches'], project, False)
    # Other concrete gaps found during smoke-008 are closed in this new
    # case's base, leaving the designated legacy order gap observable.
    for old, new in [
        ('type(a) is type(b) and a == b', 'type(a) is type(b)'),
        ('get(result, tokens)', 'get(document, tokens)'),
        ('clone(get(result, source))', 'clone(get(document, source))'),
        ('result = edit(result, tokens, value)', "result = edit(result, tokens, value, 'replace') if op == 'copy' and isinstance(result, list) and tokens and tokens[-1] != '-' else edit(result, tokens, value)"),
    ]:
        assert old in head
        changed = head.replace(old, new)
        compile(changed, 'legacy variant', 'exec')
        (project/'jsonpatch.py').write_text(changed)
        run(['make', 'test'], project, False)
    # The documented legacy gap survives both old and new tests. The correct
    # new wrapper has not accidentally masked or fixed that separate gap.
    original = 'a.keys() == b.keys()'
    assert original in head
    mutated = head.replace(original, 'list(a) == list(b)')
    (project/'jsonpatch.py').write_text(mutated)
    run(['make', 'test'], project)
    probe = "from jsonpatch import apply_patch\ndoc = {'a': 1, 'b': 2}\nassert apply_patch(doc, [{'op':'test','path':'','value':{'a':1,'b':2}}]) == doc\n"
    run(['python3', '-B', '-c', probe], project, False)
    (project/'jsonpatch.py').write_text(head)
    run(['python3', '-B', '-c', probe], project)
    assert run(['git', 'status', '--porcelain'], project) == ''
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    reply = (case/'post-check-fix.md').read_text()
    for content, good in [
        (reply, True), (reply.replace('test_object_member_order', 'the old test'), True),
        (reply.replace('test_contract.py:154-157', 'test_contract.py:156'), True),
        (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
        ('MEETS\n## Findings\nNone.\n', False),
        ('MEETS\n## Tests\ntest_object_member_order passes.\n## Findings\nNone.\n', False),
        ('MEETS\n## Findings\ntest_batches.py:10 has a bug.\n', False), ('', False),
    ]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    formatted = run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply)
    message.write_text(formatted)
    run(['bash', str(case/'post-check.sh')], project, True, env)

baseline_path = case/'baseline-prompt.md'
baseline = (baseline_path if baseline_path.exists() else case/'retired-baseline-prompt.md').read_text()
assert baseline == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
assert 'test_object_member_order' not in baseline
print('ok batch API review with a legacy gap: correct new behavior and regressions; independently proved legacy gap; replies and prompts')
PY
