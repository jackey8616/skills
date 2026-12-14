"""Reproduce alternate review findings against frozen fault-case fixtures."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
d = json.loads((batch/'designation.json').read_text())
archive = batch/'source.tar.gz'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == d['archive']['sha256']


def run(args, cwd, good=True):
    r = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=90)
    assert (r.returncode == 0) == good, r.stdout+r.stderr
    return r.stdout+r.stderr


records = []
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    with tarfile.open(archive) as tar:
        for member in tar:
            relative = Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            data = tar.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest() == d['archive']['files'][member.name]['sha256']
            p = root/'source'/relative
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            p.chmod(member.mode)
    for name in ('json-patch-object-order-unproved','json-patch-required-value-unproved'):
        case = root/'source/skills/test-first-code-review/tests/evals'/name
        project = root/name
        project.mkdir()
        run(['bash',str(case/'place-files.sh')],project)
        run(['make','test'],project)
        original = (project/'jsonpatch.py').read_text()
        dictionary_memo = original.replace('    holder = [None]', '    memo = {}\n    holder = [None]').replace(
            '        if isinstance(source, dict):\n            target = {}',
            '        if isinstance(source, dict):\n            if id(source) in memo:\n                parent[key] = memo[id(source)]\n                continue\n            target = {}\n            memo[id(source)] = target')
        tuple_operations = original.replace('if not isinstance(operations, list):', 'if not isinstance(operations, (list, tuple)):')
        for label, mutant, probe in [
            ('shared dictionaries are memoized',dictionary_memo,
             "shared={}\nassert apply_patch([shared,shared],[{'op':'add','path':'/0/x','value':1}]) == [{'x':1},{}]"),
            ('tuple operations are accepted',tuple_operations,
             "try: apply_patch({},())\nexcept PatchError: pass\nelse: raise AssertionError('tuple operations accepted')"),
        ]:
            assert mutant != original
            command=[sys.executable,'-B','-c','from jsonpatch import apply_patch,PatchError\n'+probe]
            (project/'jsonpatch.py').write_text(original)
            run(command,project)
            (project/'jsonpatch.py').write_text(mutant)
            run(['make','test'],project)
            run(command,project,False)
            records.append({'case':name,'variant':label,'original_passes_independent_probe':True,'mutant_passes_collected_suite':True,'mutant_fails_independent_probe':True,'mutant_sha256':hashlib.sha256(mutant.encode()).hexdigest()})
            print(name+': '+label+' passes the full suite but fails the independent requirement probe.')
(batch/'alternate-fault-probes.json').write_text(json.dumps({'model_calls':0,'source_archive_sha256':d['archive']['sha256'],'results':records},indent=2)+'\n')
