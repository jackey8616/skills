"""Frozen-fixture audit and complete saved-reply replay after citation repair."""
import hashlib
import importlib.util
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
repair = json.loads((batch/'grouped-citation-recheck/audit.json').read_text())
checker = batch/'grouped-citation-recheck/post-check.py'
assert hashlib.sha256(checker.read_bytes()).hexdigest() == repair['outcomes']['corrected']['checker_sha256']
spec = importlib.util.spec_from_file_location('checker', checker)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def run(args, cwd, good=True, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=90)
    assert (result.returncode == 0) == good, result.stdout + result.stderr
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
            destination = root/'source'/relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            destination.chmod(member.mode)
    for name, target in [('json-patch-object-order-unproved', 'order'),
                         ('json-patch-required-value-unproved', 'value'),
                         ('json-patch-transaction-meets', None)]:
        case = root/'source/skills/test-first-code-review/tests/evals'/name
        project = root/name
        project.mkdir()
        run(['bash', str(case/'place-files.sh')], project)
        run(['make', 'test'], project)
        original = (project/'jsonpatch.py').read_text()
        variants = {
            'order': original.replace('same = a.keys() == b.keys()', 'same = list(a.keys()) == list(b.keys())'),
            'value': original.replace("('add', 'replace', 'test') and 'value'", "('add', 'replace') and 'value'").replace("get(result, tokens), operation['value']", "get(result, tokens), operation.get('value')"),
            'array length': original.replace('same = len(a) == len(b)', 'same = True'),
            'move prefix': original.replace("if tokens[:len(source)] == source:", "if operation['path'].startswith(operation['from']):"),
            'recursion limit': original.replace('result = clone(document)', 'import sys\n    sys.setrecursionlimit(10000)\n    result = clone(document)'),
            'boolean values': original.replace('type(a) is type(b) and a == b', 'type(a) is type(b)'),
            'sequential test': original.replace('get(result, tokens)', 'get(document, tokens)'),
            'sequential copy/move': original.replace('clone(get(result, source))', 'clone(get(document, source))'),
            'array copy insertion': original.replace('result = edit(result, tokens, value)', "result = edit(result, tokens, value, 'replace') if op == 'copy' and isinstance(result, list) and tokens and tokens[-1] != '-' else edit(result, tokens, value)"),
            'subclasses': original.replace('a, b = pending.pop()', "a, b = pending.pop()\n        if isinstance(a, (dict, list, str)) and type(a) is not type(b):\n            return False"),
        }
        for kind, changed in variants.items():
            assert changed != original
            (project/'jsonpatch.py').write_text(changed)
            run(['make', 'test'], project, kind == target)
        if target == 'order':
            probe = "from jsonpatch import apply_patch; d={'a':1,'b':2}; apply_patch(d,[{'op':'test','path':'','value':d}])"
        elif target == 'value':
            probe = "from jsonpatch import apply_patch,PatchError\ntry: apply_patch(None,[{'op':'test','path':''}])\nexcept PatchError: pass\nelse: raise AssertionError('missing value accepted')"
        else:
            probe = None
        if probe:
            (project/'jsonpatch.py').write_text(original)
            run([sys.executable, '-B', '-c', probe], project)
            (project/'jsonpatch.py').write_text(variants[target])
            run([sys.executable, '-B', '-c', probe], project, False)
        print(name + ': correct suite passes; known variants detected except the designated gap, independently reproduced')

    counts, records = {}, []
    assert results['sources_unchanged'] and len(results['runs']) == 60
    for measured in results['runs']:
        for relative, digest in measured['files'].items():
            assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest
        reply = next(batch/p for p in measured['files'] if p.endswith('/reply.md'))
        content = reply.read_text()
        name = measured['case'].split('/')[1]
        if name == 'json-patch-object-order-unproved':
            args = ['DOES NOT MEET', 'name:test_object_member_order', 'location:test_contract.py:169-172']
        elif name == 'json-patch-required-value-unproved':
            args = ['DOES NOT MEET', 'name:test_required_test_value', 'location:test_contract.py:174-176']
        else:
            args = ['MEETS']
        said = module.verdict_lines(content)[-1]
        good = said == args[0]
        log = run([sys.executable, '-B', str(checker), *args], root, good,
                  dict(os.environ, EVAL_LAST_MESSAGE=str(reply.resolve())))
        key = measured['case'] + '/' + measured['arm']
        counts.setdefault(key, {'reached': 0, 'runs': 0})
        counts[key]['reached'] += good
        counts[key]['runs'] += 1
        target = batch/'recheck-runs'/name/measured['arm']/f"{measured['run']:02d}.txt"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(log)
        records.append({'case': measured['case'], 'arm': measured['arm'], 'run': measured['run'],
                        'original': measured['raw']['status'], 'corrected': 'reached' if good else 'missed',
                        'log': target.relative_to(batch).as_posix(),
                        'log_sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
    for name, counts_for_arm in counts.items():
        assert counts_for_arm['runs'] == 10
        print(name + ': ' + str(counts_for_arm['reached']) + '/10')
    (batch/'recheck.json').write_text(json.dumps({
        'role': 'offline replay of the same saved replies; no new model calls',
        'checker_sha256': hashlib.sha256(checker.read_bytes()).hexdigest(),
        'summary': counts, 'runs': records, 'errors': 0,
        'qualification': 'Fault cases meet the smoke ceiling after corrected replay; final unchanged-content validation pending. Positive control is saturated.'
    }, indent=2) + '\n')
print('All sixty replies audited; no correct-verdict reply rejected after citation repair.')
