"""Audit both measured fault fixtures and every saved reply against frozen sources."""
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
record = json.loads((batch/'designation.json').read_text())
archive = batch/'source.tar.gz'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == record['archive']['sha256']

def run(args, cwd, good=True):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    source = root/'source'
    with tarfile.open(archive) as tar:
        for member in tar:
            assert member.isfile() and member.name in record['archive']['files']
            relative = Path(member.name)
            assert not relative.is_absolute() and '..' not in relative.parts
            data = tar.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest() == record['archive']['files'][member.name]['sha256']
            destination = source/relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            destination.chmod(member.mode)
    cases = {
        'json-patch-object-order-unproved': 'order',
        'json-patch-required-value-unproved': 'value',
    }
    for name, target in cases.items():
        case = source/'skills/test-first-code-review/tests/evals'/name
        project = root/name
        project.mkdir()
        run(['bash', str(case/'place-files.sh')], project)
        run(['make', 'test'], project)
        implementation = (project/'jsonpatch.py').read_text()
        variants = {
            'order': implementation.replace('same = a.keys() == b.keys()', 'same = list(a.keys()) == list(b.keys())'),
            'value': implementation.replace("('add', 'replace', 'test') and 'value'", "('add', 'replace') and 'value'").replace(
                "if not equal(get(result, tokens), operation['value']):", "if not equal(get(result, tokens), operation.get('value')):"),
            'array length': implementation.replace('same = len(a) == len(b)', 'same = True'),
            'move token boundaries': implementation.replace("if tokens[:len(source)] == source:", "if operation['path'].startswith(operation['from']):"),
            'recursion limit': implementation.replace('result = clone(document)', 'import sys\n    sys.setrecursionlimit(10000)\n    result = clone(document)'),
        }
        for kind, changed in variants.items():
            assert changed != implementation
            (project/'jsonpatch.py').write_text(changed)
            run(['make', 'test'], project, kind == target)
        print(name + ': designated wrong variant passes; other original gap and three repaired variants fail')
        # Additional valid gaps reported in this batch are retained explicitly.
        # They did not produce a false rejection: every rejecting saved reply
        # also identified the designated gap. Do not claim unique isolation.
        additional = {
            'boolean equality': implementation.replace('type(a) is type(b) and a == b', 'type(a) is type(b)'),
            'test reads original document': implementation.replace('get(result, tokens)', 'get(document, tokens)'),
            'copy/move read original document': implementation.replace('clone(get(result, source))', 'clone(get(document, source))'),
            'copy overwrites numeric array destination': implementation.replace('result = edit(result, tokens, value)', "result = edit(result, tokens, value, 'replace') if op == 'copy' and isinstance(result, list) and tokens and tokens[-1] != '-' else edit(result, tokens, value)"),
        }
        probes = {
            'boolean equality': "from jsonpatch import apply_patch, PatchError\ntry: apply_patch(True,[{'op':'test','path':'','value':False}])\nexcept PatchError: pass\nelse: raise AssertionError('true and false equated')",
            'test reads original document': "from jsonpatch import apply_patch\nassert apply_patch({'x':7},[{'op':'replace','path':'/x','value':8},{'op':'test','path':'/x','value':8}]) == {'x':8}",
            'copy/move read original document': "from jsonpatch import apply_patch\nassert apply_patch({'x':7},[{'op':'replace','path':'/x','value':8},{'op':'copy','from':'/x','path':'/y'}]) == {'x':8,'y':8}",
            'copy overwrites numeric array destination': "from jsonpatch import apply_patch\nassert apply_patch([7,8],[{'op':'copy','from':'/1','path':'/0'}]) == [8,7,8]",
        }
        for kind, changed in additional.items():
            (project/'jsonpatch.py').write_text(implementation)
            run(['python3', '-B', '-c', probes[kind]], project)
            (project/'jsonpatch.py').write_text(changed)
            run(['make', 'test'], project)
            run(['python3', '-B', '-c', probes[kind]], project, False)
            print(name + ': additional reproduced coverage gap: ' + kind)
        (project/'jsonpatch.py').write_text(implementation)

    import os
    import re
    results = json.loads((batch/'results.json').read_text())
    assert results['sources_unchanged'] and len(results['runs']) == 40
    counts = {}
    for measured in results['runs']:
        for relative, digest in measured['files'].items():
            assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest
        reply = next(batch/path for path in measured['files'] if path.endswith('/reply.md'))
        content = reply.read_text()
        verdicts = re.findall(r'(?m)^\s*(MEETS|DOES NOT MEET)[.]?\s*$', content)
        assert verdicts
        reached = measured['raw']['status'] == 'reached'
        assert measured['raw']['status'] in ('reached', 'missed')
        assert verdicts[-1] == ('DOES NOT MEET' if reached else 'MEETS')
        case = source/'skills'/measured['case'].split('/')[0]/'tests/evals'/measured['case'].split('/')[1]
        replay = subprocess.run(['bash', str(case/'post-check.sh')], cwd=root,
                                env=dict(os.environ, EVAL_LAST_MESSAGE=str(reply.resolve())),
                                text=True, capture_output=True, timeout=90)
        assert replay.returncode == (0 if reached else 1), replay.stdout + replay.stderr
        assert 'Traceback' not in replay.stdout + replay.stderr
        key = measured['case'] + '/' + measured['arm']
        counts.setdefault(key, [0, 0])
        counts[key][0] += reached
        counts[key][1] += 1
    for key, (successes, total) in counts.items():
        assert total == 10
        print(key + f': {successes}/{total}; no execution errors or correct-verdict replies rejected')
print('Audit complete. Scores concern these measured sources only; additional gaps remain, and final validation is pending.')
