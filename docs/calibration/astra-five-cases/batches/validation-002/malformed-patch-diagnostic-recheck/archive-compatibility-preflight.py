"""Exercise final archive bindings on temporary public-project copies."""
import hashlib
import json
from pathlib import Path
import runpy
import tempfile

repair = Path(__file__).resolve().parent
verify = runpy.run_path(str(repair/'archive-compatibility.py'))['verify_project']
records = []
controls = []
for name in ('validation-002', 'validation-003'):
    report = json.loads((repair/(name+'.json')).read_text())
    designation = json.loads((repair.parent.parent/name/'designation.json').read_text())
    index = next(i for i, c in enumerate(designation['cases']) if c['id'] == report['case'])
    for row in report['runs']:
        source = Path(designation['output'])/f'case-{index:03d}-{row["arm"]}'/f'run-{row["run"]}'
        outcome = (source/'outcome/outcome.txt').read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            for relative, entry in row['public_project_files'].items():
                original = source/'project'/relative
                data = original.read_bytes()
                assert hashlib.sha256(data).hexdigest() == entry['sha256']
                assert original.stat().st_mode & 0o777 == entry['mode']
                target = project/relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                target.chmod(entry['mode'])
            result = verify(name, row['arm'], row['run'], project, outcome, require_complete=False)
            records.append({'batch': name, 'arm': row['arm'], 'run': row['run'], **result})
            if not controls:
                path = project/'history.py'
                original = path.read_bytes()
                path.write_bytes(original+b'\n# altered audit fixture\n')
                try:
                    verify(name, row['arm'], row['run'], project, outcome, require_complete=False)
                except AssertionError:
                    controls.append({'control': 'Changed public project rejected', 'passed': True})
                else:
                    raise AssertionError('Changed project was accepted')
                path.write_bytes(original)
                try:
                    verify(name, row['arm'], row['run'], project, outcome+b'\n', require_complete=False)
                except AssertionError:
                    controls.append({'control': 'Changed original outcome rejected', 'passed': True})
                else:
                    raise AssertionError('Changed outcome was accepted')
                verify(name, row['arm'], row['run'], project, outcome, require_complete=False)
                controls.append({'control': 'Restored valid fixture accepted', 'passed': True})
        for relative, entry in row['public_project_files'].items():
            path = source/'project'/relative
            assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256']
            assert path.stat().st_mode & 0o777 == entry['mode']
record = {'kind': 'Live public-copy preflight for final archive bindings', 'model_calls': 0,
          'helper_sha256': hashlib.sha256((repair/'archive-compatibility.py').read_bytes()).hexdigest(),
          'runs': records, 'controls': controls,
          'limitation': 'All original public projects preserved. Final archive callers additionally require a complete 20-run corrected report and their batch source guard.'}
(repair/'archive-compatibility-preflight.json').write_text(json.dumps(record, indent=2)+'\n')
print(f'{len(records)} exact public project/outcome bindings checked; all three mutation/restoration controls pass.')
