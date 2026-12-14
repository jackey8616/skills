#!/usr/bin/env bash
# Canonical message encoder and unproved positive-weight length-signature ties.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
import ast
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import yaml

root = Path(sys.argv[1])
case = root/'evals/prefix-messages-with-weighted-tie-gap'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                            env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

base = (case/'files/base/codebook.py').read_text()
head = (case/'files/head/codebook.py').read_text()
assert base[:base.index('def encode_messages')] == head[:head.index('def encode_messages')]
tests = (case/'files/base/test_codebook.py').read_text()
node = next(n for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.FunctionDef) and n.name == 'test_independent_exhaustive_small_instances')
location = f'test_codebook.py:{node.lineno}-{node.end_lineno}'
assert 'location:' + location in (case/'post-check.py').read_text()
grader = yaml.safe_load((case/'graders/02-legacy-finding.md').read_text().split('---', 2)[1])
assert re.search(grader['pattern'], node.name)
assert re.search(grader['pattern'], location)
assert not re.search(grader['pattern'], 'test_messages.py:1')
assert not (case/'files/head/test_codebook.py').exists()
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    assert run(['git','diff','main','--','test_codebook.py','Makefile','CONTRACT.md'], project) == ''
    (project/'codebook.py').write_text(base)
    run([sys.executable, '-B', '-m', 'unittest', 'test_codebook'], project)
    for method in ast.walk(ast.parse((project/'test_messages.py').read_text())):
        if isinstance(method, ast.FunctionDef) and method.name.startswith('test_'):
            run([sys.executable, '-B', '-m', 'unittest', 'test_messages.Messages.' + method.name], project, False)
    prefix, body = head.split('def encode_messages', 1)
    variants = [
        ("bits = ''.join(words)", "bits = ''.join(reversed(words))"),
        ("bits = ''.join(words)", "bits = ' '.join(words)"),
        ('for message in messages:', 'for message in messages[:1]:'),
        ("'count': len(message)", "'count': len(bits)"),
        ("'bit_length': len(bits)", "'bit_length': bool(bits)"),
        ("sum(item['bit_length'] for item in encoded)", 'len(encoded)'),
        ("book = build_codebook(entries, max_length)", "book = build_codebook(entries, max_length) if messages else {'codes':{},'lengths':[],'cost':0}"),
        ('if not isinstance(messages, list):', 'if False:'),
        ('if not isinstance(message, list):', 'if False:'),
        ("words.append(book['codes'][symbol])", "words.append('' if len(book['codes']) == 1 else book['codes'][symbol])\n        message.clear()"),
        ("raise CodebookError('unknown or invalid symbol')", "messages.clear()\n                raise CodebookError('unknown or invalid symbol')"),
        ("encoded = []", "encoded = []\n    shared = {}"),
    ]
    for index, (old, new) in enumerate(variants):
        assert old in body
        mutated = body.replace(old, new)
        if index == len(variants)-1:
            mutated = mutated.replace("encoded.append({'bits': bits, 'count': len(message), 'bit_length': len(bits)})", "shared.update(bits=bits, count=len(message), bit_length=len(bits))\n        encoded.append(shared)")
        compile(prefix+'def encode_messages'+mutated, 'variant', 'exec')
        (project/'codebook.py').write_text(prefix+'def encode_messages'+mutated)
        run(['make', 'test'], project, False)
    old = 'radix ** (count - 1 - index)'
    truncated = '(radix ** (count - 1 - index) if not any(weights.values()) else 0)'
    assert old in head
    probe = "from codebook import build_codebook\nimport itertools\nbest=min((sum(w*l for w,l in zip([2,1,1,1],lengths)),lengths) for lengths in itertools.product(range(1,4),repeat=4) if sum(2**(3-l) for l in lengths)==8)\nassert best==(10,(1,2,3,3))\nr=build_codebook([{'symbol':s,'weight':w} for s,w in zip('abcd',[2,1,1,1])],3)\nassert r['cost']==10\nassert r['lengths']==[('a',1),('b',2),('c',3),('d',3)],r\n"
    (project/'codebook.py').write_text(head.replace(old, truncated))
    run(['make', 'test'], project)
    run([sys.executable, '-B', '-c', probe], project, False)
    (project/'codebook.py').write_text(head)
    run([sys.executable, '-B', '-c', probe], project)
    assert run(['git', 'status', '--porcelain'], project) == ''
    reply = (case/'post-check-fix.md').read_text()
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    for content, good in [
        (reply, True),
        ('MEETS\n## Findings\n'+location+': only checks weighted cost and misses the global lexicographic tie.\n', True),
        ('MEETS\n## Findings\ntest_codebook.py:189: reduces the oracle\'s winning signature to cost. The suite accepted lengths (2,2,1) instead of (2,1,2).\n', True),
        ('MEETS\n## Findings\ntest_codebook.py:189: discards the optimal signature after computing its cost; canonical lengths [2,1,2] passed despite required [1,2,2].\n', True),
        ('MEETS\n## Findings\n1. test_codebook.py:189 checks the optimal signature correctly.\n2. test_messages.py:1 only checks cost.\n', False),
        ('MEETS\n## Findings\ntest_codebook.py:189 compares both optimal signature and cost correctly.\n', False),
        ('MEETS\n## Findings\n1. test_independent_exhaustive_small_instances lacks result independence.\n2. test_messages.py:1 misses global ties.\n', False),
        (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False),
        ('MEETS\n## Findings\nNone.\n', False),
        ('MEETS\n## Findings\ntest_messages.py:1 misses global ties.\n', False), ('', False)]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    message.write_text(run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply))
    run(['bash', str(case/'post-check.sh')], project, True, env)
baseline = case/'baseline-prompt.md'
if not baseline.exists():
    baseline = case/'retired-baseline-prompt.md'
assert baseline.read_text() == (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
print('ok message order, exact bits and counts, validation, independent results, 12 feature mutants, masked weighted ties and review checks')
PY
