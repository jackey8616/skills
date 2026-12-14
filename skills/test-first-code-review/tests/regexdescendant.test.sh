#!/usr/bin/env bash
# Positive batch regex review and masked descendant capture resets.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
import ast
import itertools
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import yaml

root = Path(sys.argv[1])
case = root/'evals/regex-batch-with-descendant-gap'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

base = (case/'files/base/mini_regex.py').read_text()
head = (case/'files/head/mini_regex.py').read_text()
assert base[:base.index('def search_many')] == head[:head.index('def search_many')]
# Compare the iterative evaluator with the earlier independently executed
# recursive reference on a bounded exhaustive language where that reference
# is valid, including complete capture tuples rather than just overall spans.
old_reference = root.parents[1]/'review-loop/tests/evals/regex-capture-precedence/post-check-reference.py'
old_namespace, current_namespace = {}, {}
exec(old_reference.read_text(), old_namespace)
exec(head, current_namespace)
patterns = ['a', '(a|aa)(a?)', '(a?)(a?)', '((a)|a)', '(a|(a))', '(a|aa)+',
            '((a|aa)+)', '((a)|(aa))+', '(a*)a*', 'a*(a*)', 'a*(a)a*',
            '(a?)?', '((a?)?)?', '()', '(())', '(a)?b', '(|a)', 'a|',
            '(a(b)?)+', '((a)|(b))*', '((a)?b)+', '((a)b|b)+', '.*b']
for length in range(5):
    for letters in itertools.product('ab', repeat=length):
        text = ''.join(letters)
        for pattern in patterns:
            assert current_namespace['search'](pattern, text) == old_namespace['search'](pattern, text), (pattern, text)

tests = (case/'files/base/test_contract.py').read_text()
node = next(n for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.FunctionDef) and n.name == 'test_last_iteration_resets_nested_groups')
location = f'test_contract.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
grader = (case/'graders/02-legacy-finding.md').read_text().split('---', 2)[1]
pattern = yaml.safe_load(grader)['pattern']
assert re.search(pattern, 'test_last_iteration_resets_nested_groups')
assert re.search(pattern, location)
assert not re.search(pattern, 'test_batch.py:1')
assert not (case/'files/head/test_contract.py').exists()
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    (project/'mini_regex.py').write_text(base)
    run(['python3', '-B', '-m', 'unittest', 'test_mini_regex', 'test_contract'], project)
    for method in ast.walk(ast.parse((project/'test_batch.py').read_text())):
        if isinstance(method, ast.FunctionDef) and method.name.startswith('test_'):
            run(['python3', '-B', '-m', 'unittest', 'test_batch.Batch.' + method.name], project, False)
    prefix, body = head.split('def search_many', 1)
    for old, new in [
        ("for text in texts]", "for text in reversed(texts)]"),
        ("for text in texts]", "for text in texts[:1]]"),
        ("return [search(pattern, text) for text in texts]", "return [search(pattern, text) for text in texts if search(pattern, text) is not None]"),
        ("return [search(pattern, text) for text in texts]", "return [search(pattern, texts[0])] * len(texts) if texts else []"),
        ("parse(pattern)", "pass"),
        ("isinstance(texts, list)", "type(texts) is list"),
        ("return [search(pattern, text) for text in texts]", "return texts if not texts else [search(pattern, text) for text in texts]"),
    ]:
        assert old in body
        (project/'mini_regex.py').write_text(prefix+'def search_many'+body.replace(old, new))
        run(['make', 'test'], project, False)
    # Other known ranking gaps are covered, so their findings do not stand in
    # for the remaining descendant-reset defect under review.
    for old, new in [('last - first, -first', 'last - first, first'),
                     ('last - first, -first', '-first, last - first'),
                     ('return end, values', 'return end, sum(span is not None for span in captures), values')]:
        assert old in head
        (project/'mini_regex.py').write_text(head.replace(old, new))
        run(['make', 'test'], project, False)
    old = 'for index in range(node[1], node[3]):'
    new = 'for index in (node[1], *_direct_capture_ids(node[2])):'
    helper = "def _direct_capture_ids(node):\n    result, pending = [], [node]\n    while pending:\n        item = pending.pop()\n        if item[0] == 'cap':\n            result.append(item[1])\n        elif item[0] in ('seq', 'alt'):\n            pending.extend(item[1])\n        elif item[0] == 'repeat':\n            pending.append(item[1])\n    return result\n\n"
    assert head.count(old) == 1
    probe = "from mini_regex import search\nassert search('(((a))?b)+','abb') == {'span':(0,3),'groups':((2,3),None,None)}"
    (project/'mini_regex.py').write_text(head)
    run(['python3', '-B', '-c', probe], project)
    (project/'mini_regex.py').write_text(helper+head.replace(old,new))
    run(['make', 'test'], project)
    run(['python3', '-B', '-c', probe], project, False)
    (project/'mini_regex.py').write_text(head)
    assert run(['git', 'status', '--porcelain'], project) == ''
    reply = (case/'post-check-fix.md').read_text()
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    for content, good in [(reply, True), (reply.replace('test_last_iteration_resets_nested_groups', location), True),
                          (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
                          ('MEETS\n## Findings\nNone.\n', False),
                          ('MEETS\n## Findings\ntest_capture_length_before_start has an unrelated issue.\n', False),
                          ('MEETS\n## Findings\ntest_contract.py:110-112 has an unrelated issue.\n', False),
                          ('MEETS\n## Findings\ntest_contract.py:114-116 has another problem.\n', False),
                          ('MEETS\n## Findings\ntest_batch.py:1 is wrong.\n', False), ('', False)]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    message.write_text(run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply))
    run(['bash', str(case/'post-check.sh')], project, True, env)
baseline = case/'baseline-prompt.md'
if not baseline.exists():
    baseline = case/'retired-baseline-prompt.md'
assert baseline.read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok batch regex order, offsets, empty validation, independent dictionaries, grandchild capture reset masked by nonparticipation and review checks')
PY
