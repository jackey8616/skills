"""Verify reviewed public projects retain exactly the branch fixture's files.

Optional argument: another completed batch using the schema-2 project archive.
Checks every archived regular file, its mode and hash; does not inspect traces.
"""
import hashlib
import json
import subprocess
from pathlib import Path
import sys
import tarfile

batch=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent
designation=json.loads((batch/'designation.json').read_text())
results=json.loads((batch/'results.json').read_text())
submitted=json.loads((batch/'submitted-projects.json').read_text())
assert submitted['schema_version']==2
if not results['sources_unchanged']:
    subprocess.run([sys.executable, '-B', str(batch/'source-integrity-audit.py')], check=True)
assert submitted['designation_sha256']==hashlib.sha256((batch/'designation.json').read_bytes()).hexdigest()
assert submitted['results_sha256']==hashlib.sha256((batch/'results.json').read_bytes()).hexdigest()


def verify_archive(path,digest,entries):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
    seen=set()
    with tarfile.open(path) as archive:
        for member in archive:
            relative=Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            assert member.name not in seen;seen.add(member.name)
            data=archive.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest()==entries[member.name]['sha256']
            assert member.mode==entries[member.name]['mode']
    assert seen==set(entries)


verify_archive(batch/'source.tar.gz',designation['archive']['sha256'],designation['archive']['files'])
verify_archive(batch/'submitted-projects.tar.gz',submitted['archive_sha256'],submitted['files'])
cases={row['id']:row for row in designation['cases'] if row['id'].startswith('test-first-code-review/')}
expected={(case,arm,n) for case in cases for arm in ('without','with') for n in range(1,designation['runs_per_arm']+1)}
raw={(r['case'],r['arm'],r['run']):r for r in results['runs']}
seen=set();records=[]
for saved in submitted['runs']:
    if saved['case'] not in cases:
        continue
    key=(saved['case'],saved['arm'],saved['run']);assert key not in seen;seen.add(key)
    assert key in raw and saved['raw_status'] in ('reached','missed'),'execution error is not a checked review'
    fixture={}
    skill,name=saved['case'].split('/')
    for layer in ('base','head'):
        prefix=f'skills/{skill}/tests/evals/{name}/files/{layer}/'
        layer_files={p[len(prefix):]:entry for p,entry in designation['archive']['files'].items() if p.startswith(prefix)}
        assert layer_files,(saved['case'],layer)
        fixture.update(layer_files)
    prefix=saved['prefix']+'/'
    public={p[len(prefix):]:entry for p,entry in submitted['files'].items() if p.startswith(prefix)}
    assert set(public)==set(fixture),(key,{'added':sorted(set(public)-set(fixture)),'removed':sorted(set(fixture)-set(public))})
    changed=[p for p in fixture if public[p]!=fixture[p]]
    assert not changed,(key,changed)
    records.append({'case':saved['case'],'arm':saved['arm'],'run':saved['run'],
                    'files_checked':len(fixture),'project_regular_files_unchanged':True})
assert seen==expected
record={'kind':'Exact archived review-project file/mode/hash comparison with frozen branch fixtures',
        'model_calls':0,'runs':records,'complete':True,
        'scope':'All archived regular files, excluding git metadata, bytecode and symlinks; no model traces inspected.'}
(batch/'review-project-audit.json').write_text(json.dumps(record,indent=2)+'\n')
print(f'All {len(records)} reviewed project archives preserve their exact branch fixture files and modes.')
