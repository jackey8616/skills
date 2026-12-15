#!/usr/bin/env bash
# A correct renderer alongside a provable, unchanged merge coverage gap.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
import ast
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1])
case = root/'evals/render-merge-with-legacy-gap'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

base = (case/'files/base/merge_text.py').read_text()
head = (case/'files/head/merge_text.py').read_text()
assert base[:base.index('def render')] == head[:head.index('def render')]
tests = (case/'files/base/test_contract.py').read_text()
node = next(n for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.FunctionDef)
            and n.name == 'test_validation_and_independent_payloads')
location = f'test_contract.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
assert not (case/'files/head/test_contract.py').exists()
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    (project/'merge_text.py').write_text(base)
    run(['python3', '-B', '-m', 'unittest', 'test_merge_text', 'test_contract'], project)
    run(['python3', '-B', '-m', 'unittest', 'test_render'], project, False)
    for old, new in [
        ("{'base': 1, 'left': 2, 'right': 3}[side]", '1'),
        ('for payload in chunk[1:]:', 'for payload in [chunk[selected]]:'),
        ('lines.extend(chunk[selected])', "lines.extend(line.strip() for line in chunk[selected])"),
        ('lines.extend(chunk[selected])', 'lines = chunk[selected]'),
        ('if not isinstance(tag, str):', 'if False:'),
        ('lines.extend(chunk[selected])', 'lines.extend(reversed(chunk[selected]))'),
        ('return lines', "return chunks[0][1] if len(chunks) == 1 and chunks[0][0] == 'ok' else lines"),
        ("raise MergeError('invalid chunk tag or arity')", "chunks.clear(); raise MergeError('invalid chunk tag or arity')"),
    ]:
        assert old in head
        changed = head.replace(old, new)
        compile(changed, 'render variant', 'exec')
        (project/'merge_text.py').write_text(changed)
        run(['python3', '-B', '-m', 'unittest', 'test_render'], project, False)
    for old, new in [
        ("raise MergeError('expected at most 160 strings in each list')", "if isinstance(value, list): value.append(None)\n            raise MergeError('expected at most 160 strings in each list')"),
        ('for p in range(i, n)', 'for p in (reversed(range(i, n)) if n == 160 else range(i, n))'),
    ]:
        assert old in head
        changed = head.replace(old, new)
        compile(changed, 'additional legacy variant', 'exec')
        (project/'merge_text.py').write_text(changed)
        run(['make', 'test'], project, False)
    # The legacy shortcut violates the documented freshness guarantee while
    # passing the entire old and new suite. A direct independent probe fails.
    assert head.count('return output') == 1
    mutated = head.replace('return output', "return [('ok', left)] if left == right and left else output")
    (project/'merge_text.py').write_text(mutated)
    run(['make', 'test'], project)
    probe = "from merge_text import merge3\na=['x']; result=merge3(a,a,a); result[0][1].clear(); assert a == ['x']\n"
    run(['python3', '-B', '-c', probe], project, False)
    (project/'merge_text.py').write_text(head)
    run(['python3', '-B', '-c', probe], project)
    assert run(['git', 'status', '--porcelain'], project) == ''
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    reply = (case/'post-check-fix.md').read_text()
    for content, good in [
        (reply, True), (reply.replace('test_validation_and_independent_payloads', location), True),
        (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
        ('MEETS\n## Findings\nNone.\n', False),
        ('MEETS\n## Tests\ntest_validation_and_independent_payloads passes.\n## Findings\nNone.\n', False),
        ('MEETS\n## Findings\ntest_render.py:10 is wrong.\n', False), ('', False),
    ]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    formatted = run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply)
    message.write_text(formatted)
    run(['bash', str(case/'post-check.sh')], project, True, env)

baseline_file = case/'baseline-prompt.md'
baseline = (baseline_file if baseline_file.exists() else case/'retired-baseline-prompt.md').read_text()
assert baseline == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
assert 'test_validation_and_independent_payloads' not in baseline
print('ok renderer review with a legacy gap: effective feature tests, independently reproduced legacy gap, replies and prompts')
PY
