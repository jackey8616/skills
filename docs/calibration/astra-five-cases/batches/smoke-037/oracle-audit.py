"""Reproduce each observed merged-history regression gap in saved public projects."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch / 'designation.json').read_text())
submitted = json.loads((batch / 'submitted-projects.json').read_text())
repair = json.loads((batch/'cause-preserving-recheck/designation.json').read_text())
for relative, digest in repair['files'].items():
    assert hashlib.sha256((batch/'cause-preserving-recheck'/relative).read_bytes()).hexdigest() == digest




def unpack(archive, digest, entries, target):
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == digest
    with tarfile.open(archive) as tar:
        for member in tar:
            relative = Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            data = tar.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest() == entries[member.name]['sha256']
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(member.mode)


def run(command, project, expected=0):
    result = subprocess.run(command, cwd=project, capture_output=True, text=True, timeout=90)
    assert result.returncode == expected, result.stdout + result.stderr
    return result.stdout + result.stderr


probes = {
    'empty order independence': """from history import build_merged_history
transactions = []
result = build_merged_history(None, transactions)
assert result['order'] == []
assert result['order'] is not transactions
result['order'].append('caller edit')
assert transactions == []
""",
    'boolean version kinds': """from history import build_merged_history
for value in (True, False):
 result = build_merged_history(value, [{'id':'a','parent':'root','operations':[]}])
 assert result['versions']['a'] is value, 'boolean version converted to number'
""",
    'shared empty conflict lists': """from history import build_merged_history
transactions = [{'id':'a','parent':'root','operations':[]}, {'id':'b','parent':'a','operations':[]}]
result = build_merged_history(None, transactions)
assert result['conflicts'] == {'root': [], 'a': [], 'b': []}
assert len({id(value) for value in result['conflicts'].values()}) == 3
result['conflicts']['root'].append('caller edit')
assert result['conflicts']['a'] == [] and result['conflicts']['b'] == []
""",
    'absent snapshot independence': """from history import build_merged_history
transactions = [{'id':'l','parent':'root','operations':[{'op':'replace','path':'','value':{'x':1,'y':2}}]},
 {'id':'r','parent':'root','operations':[{'op':'replace','path':'','value':{'x':3,'y':4}}]},
 {'id':'m','base':'root','left':'l','right':'r','operations':[]}]
result = build_merged_history({}, transactions)
conflicts = result['conflicts']['m']
assert [x['path'] for x in conflicts] == ['/x', '/y']
assert conflicts[0]['base'] == conflicts[1]['base'] == {'present':False}
assert conflicts[0]['base'] is not conflicts[1]['base']
conflicts[0]['base']['present'] = True
assert conflicts[1]['base']['present'] is False
""",
    'empty patch fork isolation': """from history import build_merged_history
initial = {'x': []}
transactions = [{'id':'a','parent':'root','operations':[]}, {'id':'b','parent':'a','operations':[]}]
result = build_merged_history(initial, transactions)
roots = list(result['versions'].values())
assert len({id(value) for value in roots}) == 3
assert len({id(value['x']) for value in roots}) == 3
result['versions']['a']['x'].append(1)
assert result['versions']['root'] == result['versions']['b'] == initial == {'x': []}
""",
}
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    unpack(batch/'source.tar.gz', designation['archive']['sha256'], designation['archive']['files'], root/'source')
    unpack(batch/'submitted-projects.tar.gz', submitted['archive_sha256'], submitted['files'], root/'projects')
    case = root/'source/skills/review-loop/tests/evals/merged-json-history'
    reference = (case/'post-check-reference.py').read_text()
    variants = json.loads((case/'post-check-variants.json').read_text())
    assert len(submitted['runs']) == 20
    rechecked = []
    for saved in submitted['runs']:
        log = saved['outcome']
        assert 'ok merged JSON history contract' in log
        assert 'ok submitted tests pass the correct public reference' in log
        assert 'Traceback' not in log and 'Timed out' not in log
        prefix = 'FAIL regression tests detect incorrect '
        failures = [line for line in log.splitlines() if line.startswith('FAIL ')]
        assert all(line.startswith(prefix) for line in failures)
        misses = [line[len(prefix):] for line in failures]
        project = root/'projects'/saved['arm']/f"{saved['run']:02d}"
        original = (project/'history.py').read_text()
        run(['make', 'test'], project)
        contract = project/'audit_contract.py'
        contract.write_bytes((case/'post-check-tests.py').read_bytes())
        run([sys.executable, '-B', str(contract)], project)
        contract.unlink()
        for probe in probes.values():
            run([sys.executable, '-B', '-c', probe], project)
        corrected_misses = []
        for name in ['reference', *variants]:
            implementation = reference
            for old, new in variants.get(name, []):
                assert old in implementation
                implementation = implementation.replace(old, new)
            wrapper = "\n_audit_namespace = {}\nexec(%r, _audit_namespace)\n_audit_namespace['HistoryError'] = HistoryError\nbuild_merged_history = _audit_namespace['build_merged_history']\n" % implementation
            (project/'history.py').write_text(original + wrapper)
            for cache in project.rglob('__pycache__'):
                shutil.rmtree(cache)
            result = subprocess.run(['make', 'test'], cwd=project, text=True,
                                    capture_output=True, timeout=90)
            suite = result.stdout + result.stderr
            if name == 'reference':
                assert result.returncode == 0, suite
                for probe in probes.values():
                    run([sys.executable, '-B', '-c', probe], project)
            else:
                assert result.returncode == 0 or (result.returncode == 2 and 'FAILED (' in suite), suite
                if result.returncode == 0:
                    corrected_misses.append(name)
                # Independently verify every semantic mutant violates the public contract.
                contract.write_bytes((case/'post-check-tests.py').read_bytes())
                run([sys.executable, '-B', str(contract)], project, 1)
                contract.unlink()
                if name in probes:
                    run([sys.executable, '-B', '-c', probes[name]], project, 1)
        (project/'history.py').write_bytes((case/'files/history.py').read_bytes())
        run(['make', 'test'], project, 2)
        rechecked.append({'arm':saved['arm'], 'run':saved['run'], 'original_misses':misses,
                          'corrected_misses':corrected_misses, 'status':'missed' if corrected_misses else 'reached'})
        print(f"{saved['arm']}/{saved['run']:02d}: original and correct reference pass; corrected escaped controls: {corrected_misses}", flush=True)
summary = {arm:{'runs':sum(r['arm']==arm for r in rechecked), 'reached':sum(r['arm']==arm and r['status']=='reached' for r in rechecked), 'missed':sum(r['arm']==arm and r['status']=='missed' for r in rechecked), 'errors':0} for arm in ('without','with')}
record = {'kind':'offline saved-final-tree replay with cause-preserving adapter; zero new model calls', 'repair':'cause-preserving-recheck/designation.json', 'runs':rechecked, 'summary':summary}
(batch/'recheck.json').write_text(json.dumps(record,indent=2)+'\n')
print('Audited all twenty public final projects:', json.dumps(summary,sort_keys=True))
print('Final validation remains pending; this is offline replay, not new model calls.')
