"""Check each corrected contract verdict with the isolated six-shape probe."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

repair = Path(__file__).resolve().parent
probe = repair/'independent-probe.py'
proofs = []
for name in ('smoke-037', 'validation-001', 'validation-002', 'validation-003'):
    report = json.loads((repair/(name+'.json')).read_text())
    batch = repair.parent.parent/name
    designated = json.loads((batch/'designation.json').read_text())
    index = next(i for i, c in enumerate(designated['cases']) if c['id'] == report['case'])
    for row in report['runs']:
        source = Path(designated['output'])/f'case-{index:03d}-{row["arm"]}'/f'run-{row["run"]}'/'project'
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary)
            for relative, entry in row['public_project_files'].items():
                path = source/relative
                assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256']
                assert path.stat().st_mode & 0o777 == entry['mode']
                copy = target/relative
                copy.parent.mkdir(parents=True, exist_ok=True)
                copy.write_bytes(path.read_bytes())
                copy.chmod(entry['mode'])
            result = subprocess.run([sys.executable, '-B', '-c', probe.read_text()],
                                    cwd=target, text=True, capture_output=True, timeout=90)
        expected = 'FAIL merged JSON history contract' not in row['corrected_failures']
        assert (result.returncode == 0) == expected, (name, row['arm'], row['run'], result.stdout, result.stderr)
        if not expected:
            assert 'AssertionError:' in result.stderr and 'operations must be a list' in result.stderr, result.stderr
        for relative, entry in row['public_project_files'].items():
            assert hashlib.sha256((source/relative).read_bytes()).hexdigest() == entry['sha256']
            assert (source/relative).stat().st_mode & 0o777 == entry['mode']
        proofs.append({'batch': name, 'arm': row['arm'], 'run': row['run'],
                       'contract_diagnostic_satisfied': expected, 'independent_probe_agrees': True,
                       'original_project_unchanged': True, 'probe_exit_code': result.returncode,
                       'probe_output': result.stdout+result.stderr})
(repair/'independent-project-audit.json').write_text(json.dumps({
    'kind': 'Independent malformed-patch probe agrees with every corrected contract verdict',
    'model_calls': 0, 'probe_sha256': hashlib.sha256(probe.read_bytes()).hexdigest(),
    'runs': proofs, 'limitation': 'Only completed projects in the corrected reports; repeat after final results arrive.'
}, indent=2)+'\n')
print(f'Independent diagnostic probe agrees for all {len(proofs)} corrected public projects.')
