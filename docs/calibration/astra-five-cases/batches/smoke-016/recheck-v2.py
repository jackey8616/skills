"""Replay completed final trees with the corrected reference; no model calls."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
repair = json.loads((batch/'recheck-v2-designation.json').read_text())
source = batch/'recheck-v2-source'
for relative, digest in repair['files'].items():
    assert hashlib.sha256((source/relative).read_bytes()).hexdigest() == digest


def manifest(project):
    return {p.relative_to(project).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in project.rglob('*') if p.is_file()}


def replay(pair):
    arm, number = pair
    run = Path(designation['output'])/f'case-000-{arm}'/f'run-{number}'
    project = run/'project'
    before = manifest(project)
    result = subprocess.run(['bash', str((source/'post-check.sh').resolve())], cwd=project,
                            text=True, capture_output=True, timeout=900)
    assert before == manifest(project), 'saved final tree changed'
    output = result.stdout + result.stderr
    assert result.returncode in (0, 1) and 'Traceback' not in output
    assert 'ok submitted tests pass the correct public reference' in output, output
    target = batch/'recheck-v2-runs'/arm/f'{number:02d}.txt'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(output)
    return {'arm': arm, 'run': number, 'corrected_status': 'reached' if result.returncode == 0 else 'missed',
            'tree_sha256': hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest(),
            'tree_unchanged': True, 'outcome': target.relative_to(batch).as_posix(),
            'outcome_sha256': hashlib.sha256(target.read_bytes()).hexdigest()}


pairs = [(arm, number) for arm in ('without', 'with') for number in range(1, 11)
         if (Path(designation['output'])/f'case-000-{arm}'/f'run-{number}/outcome/outcome.txt').exists()]
with ThreadPoolExecutor(max_workers=2) as workers:
    runs = list(workers.map(replay, pairs))
summary = {arm: {'runs': sum(r['arm'] == arm for r in runs),
                 'reached': sum(r['arm'] == arm and r['corrected_status'] == 'reached' for r in runs)}
           for arm in ('without', 'with')}
(batch/'recheck-v2.json').write_text(json.dumps({'kind': 'offline replay; no new model calls',
    'model_calls': 0, 'complete': len(runs) == 20, 'summary': summary, 'runs': runs}, indent=2) + '\n')
print(json.dumps(summary, indent=2))
