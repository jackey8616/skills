"""Reproduce observed index coverage gaps and replay all twenty saved reviews."""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
results = json.loads((batch/'results.json').read_text())
repair = batch/'alternate-index-citation-recheck'
for relative, digest in json.loads((repair/'designation.json').read_text())['files'].items():
    assert hashlib.sha256((repair/relative).read_bytes()).hexdigest() == digest


def run(args, cwd, good=True, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, text=True, capture_output=True, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr


archive = batch/'source.tar.gz'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == designation['archive']['sha256']
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    with tarfile.open(archive) as tar:
        for member in tar:
            relative = Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            data = tar.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest() == designation['archive']['files'][member.name]['sha256']
            path = root/'source'/relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(member.mode)
    case = root/'source/skills/test-first-code-review/tests/evals/batch-patch-with-index-gap'
    project = root/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    head = (project/'jsonpatch.py').read_text()
    variants = [
        ('leading zeros masked by length guard', "r'0|[1-9][0-9]*'", "r'[0-9]+'",
         "apply_patch(list(range(10)),[{'op':'replace','path':'/01','value':99}])", False),
        ('valid multidigit index absent', "if len(token) > len(str(size)):", "if len(token) > 1:",
         "assert apply_patch(list(range(12)),[{'op':'test','path':'/11','value':11}]) == list(range(12))", True),
        ('trailing space and newline absent', "def index(token, size, insert=False):", "def index(token, size, insert=False):\n    token = token.rstrip()",
         "apply_patch([10,20],[{'op':'replace','path':'/1\\n','value':99}])", False),
        ('leading zeros in read/traversal absent', 'root = root[index(token, len(root))]',
         "root = root[index(str(int(token)), len(root)) if re.fullmatch(r'[0-9]+', token) else index(token, len(root))]",
         "apply_patch([10,20],[{'op':'test','path':'/01','value':20}])", False),
        ('non-ASCII digit after ASCII first digit absent', "r'0|[1-9][0-9]*'", "r'0|[1-9]\\d*'",
         "apply_patch(list(range(12)),[{'op':'replace','path':'/1١','value':99}])", False),
    ]
    for name, old, new, expression, success in variants:
        assert old in head
        prefix = 'from jsonpatch import apply_patch,PatchError\n'
        probe = prefix + expression if success else prefix+'try:\n '+expression+'\nexcept PatchError: pass\nelse: raise AssertionError("invalid index accepted")'
        (project/'jsonpatch.py').write_text(head)
        run([sys.executable, '-B', '-c', probe], project)
        (project/'jsonpatch.py').write_text(head.replace(old, new))
        run(['make', 'test'], project)
        run([sys.executable, '-B', '-c', probe], project, False)
        print('Confirmed legacy gap:', name)
    (project/'jsonpatch.py').write_bytes((case/'files/base/jsonpatch.py').read_bytes())
    run([sys.executable, '-B', '-m', 'unittest', 'test_jsonpatch', 'test_contract'], project)
    for node in ast.walk(ast.parse((project/'test_batches.py').read_text())):
        if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'):
            run([sys.executable, '-B', '-m', 'unittest', 'test_batches.Batches.'+node.name], project, False)
    (project/'jsonpatch.py').write_text(head)
    assert results['sources_unchanged'] and len(results['runs']) == 20
    # Manual inspection: these reviews identify real old array-index gaps.
    # Other replies identify other issues, but none identifies an index gap.
    accepted = {'without': {1, 6, 9, 10}, 'with': {3, 5, 9, 10}}
    records = []
    for measured in results['runs']:
        arm, number = measured['arm'], measured['run']
        for relative, digest in measured['files'].items():
            assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest
        reply = next(batch/p for p in measured['files'] if p.endswith('/reply.md'))
        env = dict(os.environ, EVAL_LAST_MESSAGE=str(reply.resolve()))
        raw_good = measured['raw']['outcome']['status'] == 'reached'
        run(['bash', str(case/'post-check.sh')], project, raw_good, env)
        good = number in accepted[arm]
        output = run(['bash', str(repair/'case/post-check.sh')], project, good, env)
        records.append({'arm':arm,'run':number,'raw_status':'reached' if raw_good else 'missed',
                        'replayed_status':'reached' if good else 'missed','reply':reply.relative_to(batch).as_posix(),
                        'reply_sha256':hashlib.sha256(reply.read_bytes()).hexdigest(),'output':output})
    record = {'kind':'offline replay; no new model calls','model_calls':0,
              'summary':{arm:{'runs':10,'reached':len(accepted[arm]),'errors':0} for arm in accepted},
              'limitation':'The citation checker accepts a valid coverage finding in either old index-test range; successes are not claimed to all identify the particular masked leading-zero example. All observed accepted alternate findings are independently reproduced above. The new feature has effective tests but not exhaustive mutation coverage.',
              'runs':records}
    (batch/'recheck.json').write_text(json.dumps(record,indent=2)+'\n')
    print('All 20 saved replies audited and replayed: corrected without 4/10, with 4/10, zero errors.')
    print('With run 9 changes from missed to reached: precise alternative index-test citation at line 110.')
print('Smoke ceiling met; final validation and independent review remain pending.')
