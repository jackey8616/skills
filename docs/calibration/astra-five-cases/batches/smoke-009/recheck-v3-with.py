"""Replay the corrected outcome check on saved trees; make no model calls."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
recheck = json.loads((batch/'recheck-v3-designation.json').read_text())
source = batch/'recheck-v3-source'
for relative, expected in recheck['files'].items():
    assert hashlib.sha256((source/relative).read_bytes()).hexdigest() == expected


def manifest(project):
    return {p.relative_to(project).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in project.rglob('*') if p.is_file()}


def replay(number):
    run = Path(designation['output'])/'case-000-with'/f'run-{number}'
    original = (run/'outcome/outcome.txt').read_text()
    project = run/'project'
    before = manifest(project)
    result = subprocess.run(['bash', str(source/'post-check.sh')], cwd=project,
                            text=True, capture_output=True, timeout=600)
    after = manifest(project)
    assert before == after, 'Replay changed saved final tree'
    output = result.stdout + result.stderr
    assert result.returncode in (0, 1)
    destination = batch/'recheck-v3-runs'/'with'/f'{number:02d}'
    destination.mkdir(parents=True, exist_ok=True)
    (destination/'outcome.txt').write_text(output)
    return {'arm': 'with', 'run': number,
            'original_outcome_log': original,
            'corrected_status': ('checker-error' if 'FAIL submitted tests pass the correct public reference' in output else 'reached' if result.returncode == 0 else 'missed'),
            'corrected_returncode': result.returncode,
            'source_tree_sha256': hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest(),
            'tree_unchanged': before == after,
            'outcome': (destination/'outcome.txt').relative_to(batch).as_posix(),
            'outcome_sha256': hashlib.sha256(output.encode()).hexdigest()}


with ThreadPoolExecutor(max_workers=2) as workers:
    runs = list(workers.map(replay, range(1, 11)))
record = {'kind': 'offline recheck, not fresh measurements; reference compatibility failures are unresolved errors, not model misses', 'model_calls': 0,
          'original_with': {'runs': 10, 'reached': 1, 'raw_result_not_used_for_qualification': True},
          'corrected_with': {'runs': 10, 'reached': sum(r['corrected_status'] == 'reached' for r in runs),
                                'errors': sum(r['corrected_status'] == 'checker-error' for r in runs),
                             'missed': sum(r['corrected_status'] == 'missed' for r in runs)},
          'runs': runs}
(batch/'recheck-v3-with.json').write_text(json.dumps(record, indent=2)+'\n')
print(json.dumps({key: value for key, value in record.items() if key != 'runs'}, indent=2))
