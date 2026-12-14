"""Incrementally check completed public projects without touching live runs."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
oracle = batch/'independent-arborescence-oracle.py'
oracle_hash = hashlib.sha256(oracle.read_bytes()).hexdigest()
preflight = json.loads((batch/'subset-oracle-preflight-py314.json').read_text())
assert oracle_hash == preflight['oracle_sha256']
progress = batch/'submitted-oracle-progress.json'
previous = json.loads(progress.read_text())
records = {(r['arm'], r['run']): r for r in previous['runs']}


def public_files(project):
    return {p.relative_to(project).as_posix(): {
        'sha256': hashlib.sha256(p.read_bytes()).hexdigest(),
        'mode': p.stat().st_mode & 0o777}
        for p in project.rglob('*') if p.is_file() and not p.is_symlink()
        and '.git' not in p.relative_to(project).parts
        and '__pycache__' not in p.relative_to(project).parts and p.suffix != '.pyc'}


for arm in ('without', 'with'):
    for number in range(1, 11):
        source = Path(designation['output'])/f'case-000-{arm}'/f'run-{number}'
        outcome = source/'outcome/outcome.txt'
        if not outcome.is_file():
            continue
        project = source/'project'
        before = public_files(project)
        for name in before:
            assert 'transport' not in Path(name).parts and not Path(name).name.startswith('rollout-')
        digest = hashlib.sha256(outcome.read_bytes()).hexdigest()
        key = arm, number
        if key in records:
            assert records[key]['public_project_files'] == before
            assert records[key]['outcome_sha256'] == digest
            continue
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary)
            for name, entry in before.items():
                destination = target/name
                destination.parent.mkdir(parents=True, exist_ok=True)
                data = (project/name).read_bytes()
                assert hashlib.sha256(data).hexdigest() == entry['sha256']
                destination.write_bytes(data)
                destination.chmod(entry['mode'])
            driver = target/'audit_independent_arborescence.py'
            assert not driver.exists()
            driver.write_bytes(oracle.read_bytes())
            result = subprocess.run([sys.executable, '-B', str(driver)], cwd=target,
                                    text=True, capture_output=True, timeout=90)
        assert public_files(project) == before
        record = {'arm': arm, 'run': number,
                  'independent_oracle': 'passed' if result.returncode == 0 else 'failed',
                  'output': result.stdout+result.stderr, 'public_project_files': before,
                  'outcome_sha256': digest,
                  'raw_outcome_failures': [line for line in outcome.read_text().splitlines()
                                           if line.startswith('FAIL ')]}
        records[key] = record
        progress.write_text(json.dumps({
            'kind': 'Independent edge-subset oracle on completed public project copies',
            'checked_at': datetime.now(timezone.utc).isoformat(), 'model_calls': 0,
            'oracle_sha256': oracle_hash, 'runs': list(records.values()),
            'limits': 'Only completed projects listed; final archives, frozen-checker replay and whole-batch source verification are still required.'
        }, indent=2)+'\n')
        assert result.returncode == 0, record
        print(f'{arm}/{number}: independent oracle passed; public files unchanged', flush=True)
print(f'{len(records)} completed projects independently checked')
