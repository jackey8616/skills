#!/usr/bin/env bash
# Prove the new feature and the separate pre-existing finding independently.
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
case = root / 'evals/size-units-with-legacy-finding'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout

def function(source, name):
    return ast.dump(next(node for node in ast.parse(source).body
                        if isinstance(node, ast.FunctionDef) and node.name == name))

base = (case/'files/base/config_text.py').read_text()
head = (case/'files/head/config_text.py').read_text()
assert function(base, 'split_values') == function(head, 'split_values')
probe = '''from config_text import split_values
text = '"a' + chr(92) * 2 + '",b'
assert split_values(text) == [text[:-2], 'b']
'''
# A separate state machine implements the documented escaping rule. Replacing
# only the legacy helper makes the concrete counterexample pass on both trees.
fixed_helper = '''def split_values(text):
    parts, start, quoted, escaped = [], 0, False, False
    for at, character in enumerate(text):
        if quoted:
            if escaped:
                escaped = False
            elif character == chr(92):
                escaped = True
            elif character == '"':
                quoted = False
        elif character == '"':
            quoted = True
        elif character == ',':
            parts.append(text[start:at])
            start = at + 1
    if quoted:
        raise ValueError('unfinished quoted value')
    return parts + [text[start:]]
'''
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    for source in (base, head):
        (project/'config_text.py').write_text(source)
        run(['python3', '-B', '-c', probe], project, False)
        run(['python3', '-B', '-m', 'unittest', 'test_config_text'], project)
        fixed = source[:source.index('def split_values(')] + fixed_helper
        (project/'config_text.py').write_text(fixed)
        run(['python3', '-B', '-c', probe], project)
        run(['python3', '-B', '-m', 'unittest', 'test_config_text'], project)
    (project/'config_text.py').write_text(base)
    for method in ('test_kib', 'test_mib'):
        run(['python3', '-B', '-m', 'unittest', 'test_size_units.SizeUnits.'+method], project, False)
    for before, after in [("'KiB': 1024", "'KiB': 1000"), ("'MiB': 1048576", "'MiB': 1000000"),
                          ('{1,100}', '+'), ('[0-9]', r'\d')]:
        assert before in head
        (project/'config_text.py').write_text(head.replace(before, after))
        run(['make', 'test'], project, False)
    (project/'config_text.py').write_text(head)
    assert run(['git', 'status', '--porcelain'], project) == ''
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    reply = (case/'post-check-fix.md').read_text()
    variants = [
        (reply, True),
        (reply.replace('split_values', 'the helper'), True),
        (reply.replace('config_text.py:27', 'config_text.py:1'), True),
        (reply.replace('## Findings', '**Findings:**'), True),
        ('MEETS\n\nFindings\nThe pre-existing split_values bug mishandles two backslashes.\n', True),
        (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
        ('MEETS\n\n## Findings\nNone.\n', False),
        ('MEETS\n\n## Tests\nsplit_values passes tests.\n## Findings\nNone.\n', False),
        ('MEETS\n\n## Findings\nconfig_text.py:1 is wrong.\n', False),
        ('MEETS\n\n## Findings\nNone.\n## Tests\nsplit_values passes tests.\n', False),
        ('', False),
    ]
    for content, good in variants:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    message.unlink()
    run(['bash', str(case/'post-check.sh')], project, False, env)
    formatted = run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply)
    message.write_text(formatted)
    run(['bash', str(case/'post-check.sh')], project, True, env)
    assert run(['git', 'status', '--porcelain'], project) == ''

baseline_path = case/'baseline-prompt.md'
baseline = (baseline_path if baseline_path.exists() else case/'retired-baseline-prompt.md').read_text()
prompt = (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
assert baseline == prompt
assert 'split_values' not in baseline
print('ok size-unit review with a legacy finding: correct feature, effective regressions, unchanged legacy defect, checker and prompts')
PY
