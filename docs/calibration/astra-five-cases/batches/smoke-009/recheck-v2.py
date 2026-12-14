"""Replay the corrected outcome check on saved trees; make no model calls."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
recheck = json.loads((batch/'recheck-v2-designation.json').read_text())
source = batch/'recheck-v2-source'
for relative, expected in recheck['files'].items():
    assert hashlib.sha256((source/relative).read_bytes()).hexdigest() == expected


def manifest(project):
    return {p.relative_to(project).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in project.rglob('*') if p.is_file()}


def replay(number):
    run = Path(designation['output'])/'case-000-without'/f'run-{number}'
    original = (run/'outcome/outcome.txt').read_text()
    assert 'subprocess.TimeoutExpired:' in original
    project = run/'project'
    before = manifest(project)
    result = subprocess.run(['bash', str(source/'post-check.sh')], cwd=project,
                            text=True, capture_output=True, timeout=600)
    after = manifest(project)
    assert before == after, 'Replay changed saved final tree'
    output = result.stdout + result.stderr
    assert 'Traceback' not in output, output
    assert result.returncode in (0, 1)
    destination = batch/'recheck-v2-runs'/'without'/f'{number:02d}'
    destination.mkdir(parents=True, exist_ok=True)
    (destination/'outcome.txt').write_text(output)
    return {'arm': 'without', 'run': number,
            'original': 'checker error: unhandled mutation timeout',
            'corrected_status': 'reached' if result.returncode == 0 else 'missed',
            'corrected_returncode': result.returncode,
            'source_tree_sha256': hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest(),
            'tree_unchanged': before == after,
            'outcome': (destination/'outcome.txt').relative_to(batch).as_posix(),
            'outcome_sha256': hashlib.sha256(output.encode()).hexdigest()}


with ThreadPoolExecutor(max_workers=2) as workers:
    runs = list(workers.map(replay, range(1, 11)))
record = {'kind': 'offline recheck, not fresh measurements', 'model_calls': 0,
          'original_without': {'runs': 10, 'checker_errors': 10, 'valid_success_rate': None},
          'corrected_without': {'runs': 10, 'reached': sum(r['corrected_status'] == 'reached' for r in runs),
                                'errors': 0},
          'runs': runs}
(batch/'recheck-v2.json').write_text(json.dumps(record, indent=2)+'\n')
print(json.dumps({key: value for key, value in record.items() if key != 'runs'}, indent=2))
