"""Verify retained source archives and exported public evidence; no model calls.

This checks preservation, not oracle validity or qualification. Live process
status must be established separately through the actual execution handles.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import tarfile

root = Path(__file__).resolve().parent
records = []


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


for batch in sorted((root/'batches').iterdir()):
    designation_path = batch/'designation.json'
    if not designation_path.is_file():
        continue
    designation = json.loads(designation_path.read_text())
    archive = batch/designation['archive']['path']
    assert digest(archive) == designation['archive']['sha256'], batch.name
    seen = set()
    with tarfile.open(archive) as tar:
        for member in tar:
            relative = Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            assert member.name not in seen
            seen.add(member.name)
            data = tar.extractfile(member).read()
            expected = designation['archive']['files'][member.name]
            assert hashlib.sha256(data).hexdigest() == expected['sha256'], (batch.name, member.name)
            assert member.mode == expected['mode'], (batch.name, member.name)
    assert seen == set(designation['archive']['files']), batch.name
    for case in designation['cases']:
        skill, name = case['id'].split('/')
        prefix = f'skills/{skill}/tests/evals/{name}/'
        case_files = {relative[len(prefix):]: {**entry, 'link': None}
                      for relative, entry in designation['archive']['files'].items()
                      if relative.startswith(prefix)}
        assert case_files == case['files'], (batch.name, case['id'])
        assert hashlib.sha256(json.dumps(case_files, sort_keys=True).encode()).hexdigest() == case['identity']
        assert case_files['baseline-prompt.md']['sha256'] == case['baseline_prompt_sha256']
    record = {'batch': batch.name, 'source_files_verified': len(seen),
              'case_manifests_and_identities_verified': len(designation['cases']),
              'designation_sha256': digest(designation_path),
              'archive_sha256': digest(archive)}
    results_path = batch/'results.json'
    if results_path.exists():
        results = json.loads(results_path.read_text())
        # Preserve and classify source-integrity failures too. This inventory
        # verifies retained evidence; it does not qualify a benchmark result.
        assert isinstance(results['sources_unchanged'], bool), batch.name
        assert digest(batch/'raw-evaluator.json') == results['raw_report_sha256'], batch.name
        expected = {(case['id'], arm, n) for case in designation['cases']
                    for arm in ('without', 'with')
                    for n in range(1, designation['runs_per_arm']+1)}
        actual = {(run['case'], run['arm'], run['run']) for run in results['runs']}
        assert len(results['runs']) == len(actual) and actual == expected, batch.name
        checked = 0
        for run in results['runs']:
            for relative, expected_hash in run['files'].items():
                relative_path = Path(relative)
                assert not relative_path.is_absolute() and '..' not in relative_path.parts
                assert digest(batch/relative) == expected_hash, (batch.name, relative)
                checked += 1
        record.update(state='exported' if results['sources_unchanged'] else 'exported_source_difference',
                      sources_unchanged=results['sources_unchanged'],
                      runs=len(actual), public_files_verified=checked,
                      results_sha256=digest(results_path))
    elif (batch/'not-executed.json').exists():
        withdrawn = json.loads((batch/'not-executed.json').read_text())
        assert withdrawn['model_runs'] == 0
        record.update(state='withdrawn_before_execution', recorded_model_calls=0,
                      record_sha256=digest(batch/'not-executed.json'))
    else:
        record.update(state='not_yet_exported',
                      note='This offline inventory does not establish live execution status.')
    records.append(record)

summary = {state: sum(record['state'] == state for record in records)
           for state in sorted({record['state'] for record in records})}
report = {'kind': 'Source and exported public evidence preservation inventory',
          'checked_at': datetime.now(timezone.utc).isoformat(), 'model_calls': 0,
          'limits': 'Does not establish oracle correctness, score validity, live process status, or final qualification.',
          'summary': summary, 'batches': records}
(root/'evidence-inventory.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps(summary, indent=2))
