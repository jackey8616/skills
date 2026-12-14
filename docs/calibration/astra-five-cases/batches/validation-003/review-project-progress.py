"""Compare completed public review trees with their frozen branch fixtures."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
records = []
for index, case in enumerate(designation['cases']):
    if not case['id'].startswith('test-first-code-review/'):
        continue
    skill, name = case['id'].split('/')
    prefix = f'skills/{skill}/tests/evals/{name}/'
    frozen = Path(designation['snapshot'])/prefix
    fixture = {}
    for layer in ('base', 'head'):
        layer_prefix = prefix+'files/'+layer+'/'
        files = {p[len(layer_prefix):]: e for p, e in designation['archive']['files'].items()
                 if p.startswith(layer_prefix)}
        assert files
        for relative, entry in files.items():
            path = frozen/'files'/layer/relative
            assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256']
            assert path.stat().st_mode & 0o777 == entry['mode']
        fixture.update(files)
    for arm in ('without', 'with'):
        for number in range(1, 11):
            run = Path(designation['output'])/f'case-{index:03d}-{arm}'/f'run-{number}'
            outcome = run/'outcome/outcome.txt'
            if not outcome.is_file():
                continue
            project = run/'project'
            public = {}
            for path in project.rglob('*'):
                relative = path.relative_to(project)
                if (not path.is_file() or path.is_symlink() or '.git' in relative.parts
                        or '__pycache__' in relative.parts or path.suffix == '.pyc'):
                    continue
                assert 'transport' not in relative.parts and not path.name.startswith('rollout-')
                public[relative.as_posix()] = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                                               'mode': path.stat().st_mode & 0o777}
            assert public == fixture, (case['id'], arm, number,
                {'added': sorted(set(public)-set(fixture)), 'removed': sorted(set(fixture)-set(public)),
                 'changed': sorted(p for p in set(public)&set(fixture) if public[p] != fixture[p])})
            records.append({'case': case['id'], 'arm': arm, 'run': number,
                            'files_checked': len(fixture), 'public_regular_files_unchanged': True,
                            'public_files': public, 'outcome_sha256': hashlib.sha256(outcome.read_bytes()).hexdigest()})
(batch/'review-project-progress.json').write_text(json.dumps({
    'kind': 'Exact completed public-review project comparisons with frozen fixtures',
    'checked_at': datetime.now(timezone.utc).isoformat(), 'model_calls': 0,
    'all_review_projects_complete': len(records) == 100, 'runs': records,
    'scope': 'All regular public files and modes; excludes git metadata, bytecode and symlinks. Does not replace final archive comparison.'
}, indent=2)+'\n')
print(f'All {len(records)} completed public review projects exactly match the frozen branch fixtures.')
