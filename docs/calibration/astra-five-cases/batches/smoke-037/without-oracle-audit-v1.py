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
submitted = json.loads((batch / 'submitted-without-projects.json').read_text())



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
    unpack(batch/'submitted-without-projects.tar.gz', submitted['archive_sha256'], submitted['files'], root/'projects')
    case = root/'source/skills/review-loop/tests/evals/merged-json-history'
    reference = (case/'post-check-reference.py').read_text()
    variants = json.loads((case/'post-check-variants.json').read_text())
    assert len(submitted['runs']) == 10
    for saved in submitted['runs']:
        log = saved['outcome']
        assert 'ok merged JSON history contract' in log
        assert 'ok submitted tests pass the correct public reference' in log
        assert 'Traceback' not in log and 'Timed out' not in log
        prefix = 'FAIL regression tests detect incorrect '
        failures = [line for line in log.splitlines() if line.startswith('FAIL ')]
        assert all(line.startswith(prefix) for line in failures)
        misses = [line[len(prefix):] for line in failures]
        assert set(misses) <= probes.keys(), misses
        project = root/'projects'/saved['arm']/f"{saved['run']:02d}"
        original = (project/'history.py').read_text()
        run(['make', 'test'], project)
        contract = project/'audit_contract.py'
        contract.write_bytes((case/'post-check-tests.py').read_bytes())
        run([sys.executable, '-B', str(contract)], project)
        contract.unlink()
        for probe in probes.values():
            run([sys.executable, '-B', '-c', probe], project)
        for name in ['reference', *misses]:
            implementation = reference
            for old, new in variants.get(name, []):
                assert old in implementation
                implementation = implementation.replace(old, new)
            wrapper = """
_candidate_HistoryError = HistoryError
_audit_namespace = {}
exec(%r, _audit_namespace)
def build_merged_history(initial, transactions):
    try:
        return _audit_namespace['build_merged_history'](initial, transactions)
    except _audit_namespace['HistoryError'] as exc:
        raise _candidate_HistoryError(str(exc)) from exc
""" % implementation
            (project/'history.py').write_text(original + wrapper)
            for cache in project.rglob('__pycache__'):
                shutil.rmtree(cache)
            run(['make', 'test'], project)
            if name == 'reference':
                for probe in probes.values():
                    run([sys.executable, '-B', '-c', probe], project)
            else:
                run([sys.executable, '-B', '-c', probes[name]], project, 1)
        print(f"{saved['arm']}/{saved['run']:02d}: original and correct reference pass; independently reproduced escaped controls: {misses}", flush=True)
print('Audited all ten public without-skill projects: 2 reached, 8 substantive regression misses, no functional or checker errors.')
print('With-skill measurements and final validation remain pending; this is offline replay, not new model calls.')
