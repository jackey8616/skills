"""Archive public project trees after export; optional args: batch, destination."""
import gzip
import hashlib
import io
import json
import subprocess
from pathlib import Path
import sys
import tarfile

batch = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
destination = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else batch
designation = json.loads((batch / 'designation.json').read_text())
results = json.loads((batch / 'results.json').read_text())
if not results['sources_unchanged']:
    subprocess.run([sys.executable, '-B', str(batch/'source-integrity-audit.py')], check=True)
cases = [case['id'] for case in designation['cases']]
assert len(results['runs']) == len(cases) * 2 * designation['runs_per_arm']
expected = {(case, arm, number) for case in cases for arm in ('without', 'with')
            for number in range(1, designation['runs_per_arm'] + 1)}
assert {(r['case'], r['arm'], r['run']) for r in results['runs']} == expected
destination.mkdir(parents=True, exist_ok=True)
archive = destination / 'submitted-projects.tar.gz'
index_path = destination / 'submitted-projects.json'
assert not archive.exists() and not index_path.exists(), 'Preserve existing archives'
entries, runs = [], []
for run in results['runs']:
    for relative, digest in run['files'].items():
        assert hashlib.sha256((batch / relative).read_bytes()).hexdigest() == digest
    case_number = cases.index(run['case'])
    project = (Path(designation['output']) / f"case-{case_number:03d}-{run['arm']}"
               / f"run-{run['run']}" / 'project')
    prefix = f"{run['case']}/{run['arm']}/{run['run']:02d}"
    status = (run['raw'].get('outcome') or {}).get('status', 'unable')
    if status in ('reached', 'missed'):
        assert project.is_dir(), (prefix, 'missing completed project')
    runs.append({'case': run['case'], 'arm': run['arm'], 'run': run['run'],
                 'prefix': prefix, 'raw_status': status,
                 'project_available': project.is_dir()})
    for path in sorted(project.rglob('*')) if project.is_dir() else []:
        relative = path.relative_to(project)
        if (not path.is_file() or path.is_symlink() or '.git' in relative.parts
                or '__pycache__' in relative.parts or path.suffix == '.pyc'):
            continue
        assert 'transport' not in relative.parts
        assert not (path.name.startswith('rollout-') and path.suffix == '.jsonl')
        entries.append((path, prefix + '/' + relative.as_posix()))
index = {}
with archive.open('xb') as raw:
    with gzip.GzipFile(fileobj=raw, mode='wb', mtime=0, filename='') as zipped:
        with tarfile.open(fileobj=zipped, mode='w') as tar:
            for path, relative in entries:
                data = path.read_bytes()
                member = tarfile.TarInfo(relative)
                member.size = len(data)
                member.mode = path.stat().st_mode & 0o777
                tar.addfile(member, io.BytesIO(data))
                assert relative not in index
                index[relative] = {'sha256': hashlib.sha256(data).hexdigest(),
                                   'mode': member.mode}
record = {'schema_version': 2,
          'scope': 'Public project files only; no git metadata, model traces or transport data',
          'designation_sha256': hashlib.sha256((batch / 'designation.json').read_bytes()).hexdigest(),
          'results_sha256': hashlib.sha256((batch / 'results.json').read_bytes()).hexdigest(),
          'archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
          'files': index, 'runs': runs}
index_path.write_text(json.dumps(record, indent=2) + '\n')
print(f'Archived {len(runs)} public projects/availability records across {len(cases)} cases.')
