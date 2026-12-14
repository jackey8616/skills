"""Bind the completed historical batch's evidence without qualifying its set."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

batch = Path(__file__).resolve().parent
hashes = {}


def read(path):
    path = Path(path)
    hashes[str(path.relative_to(batch)) if path.is_relative_to(batch) else str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return json.loads(path.read_text())


def keyed(rows):
    result = {(r['case'], r['arm'], r['run']): r for r in rows}
    assert len(result) == len(rows)
    return result


designation = read(batch/'designation.json')
results = read(batch/'results.json')
assert results['model'] == designation['model'] == 'gpt-6.3-astra'
assert results['vendor_version'] == designation['vendor_version'] == 'codex-cli 0.177.1'
assert designation['runs_per_arm'] == 10
expected = {(c['id'], a, n) for c in designation['cases'] for a in ('without', 'with') for n in range(1, 11)}
assert len(expected) == 200
raw = keyed(results['runs'])
assert set(raw) == expected
for row in raw.values():
    assert row['raw']['outcome']['status'] in ('reached', 'missed'), 'Execution errors are not misses'
    for relative, digest in row['files'].items():
        assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest
assert results['sources_unchanged'] is False
source = read(batch/'source-integrity-audit.json')
assert source['raw_sources_unchanged'] is False
assert source['declared_source_files_unchanged'] and source['declared_source_files_checked'] == 272
assert source['cache_header_matches_source'] and source['cache_code_exactly_equals_compiled_frozen_source']
assert source['raw_results_sha256'] == hashes['results.json']
controls = read(batch/'source-integrity-controls.json')
assert len(controls['runs']) == 5
assert all((r['exit_code'] == 0) == r['expected_success'] for r in controls['runs'])

submitted = read(batch/'submitted-projects.json')
assert submitted['designation_sha256'] == hashes['designation.json']
assert submitted['results_sha256'] == hashes['results.json']
assert hashlib.sha256((batch/'submitted-projects.tar.gz').read_bytes()).hexdigest() == submitted['archive_sha256']
assert set(keyed(submitted['runs'])) == expected
replay = keyed(read(batch/'replay.json')['runs'])
assert set(replay) == expected
assert all(r['agrees_with_raw'] is True and r['replay_status'] == raw[k]['raw']['outcome']['status'] for k, r in replay.items())

reviews = {k for k in expected if k[0].startswith('test-first-code-review/')}
projects = read(batch/'review-project-audit.json')
assert projects['complete'] and set(keyed(projects['runs'])) == reviews
assert all(r['project_regular_files_unchanged'] for r in projects['runs'])
semantic = read(batch/'review-semantic-audit.json')
assert semantic['complete'] and set(keyed(semantic['runs'])) == reviews
for relative, digest in semantic['components'].items():
    assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest
statuses = {k: r['raw']['outcome']['status'] for k, r in raw.items()}
for row in semantic['runs']:
    key = row['case'], row['arm'], row['run']
    assert row['review_status'] == row['replayed_status']
    reply = next(batch/p for p in raw[key]['files'] if p.endswith('/reply.md'))
    outcome = next(batch/p for p in raw[key]['files'] if p.endswith('/outcome.txt'))
    assert hashlib.sha256(reply.read_bytes()).hexdigest() == row['public_reply_sha256']
    assert hashlib.sha256(outcome.read_bytes()).hexdigest() == row['outcome_sha256']
    statuses[key] = row['review_status']
for repair_name, case_name in [('combined-index-range-recheck', 'batch-patch-with-index-gap'),
                               ('empty-cross-call-sharing-recheck', 'history-summary-with-empty-order-gap')]:
    repair = batch.parent/'validation-003'/repair_name
    latest = read(repair/'replay.json')
    assert latest['complete']
    assert latest['repair_designation_sha256'] == hashlib.sha256((repair/'designation.json').read_bytes()).hexdigest()
    rows = [r for r in latest['runs'] if r['batch'] == batch.name]
    assert {(r['arm'], r['run']) for r in rows} == {(a, n) for a in ('without', 'with') for n in range(1, 11)}
    for row in rows:
        key = 'test-first-code-review/'+case_name, row['arm'], row['run']
        assert statuses[key] == row['corrected_status']

general = keyed(read(batch/'implementation-probes.json')['runs'])
prefix = read(batch/'prefix-audit.json')
prefix_name = 'review-loop/canonical-length-limited-prefix-code'
special = keyed([{'case': prefix_name, **r} for r in prefix['runs']])
assert len(general) == 80 and len(special) == 20
assert not set(general) & set(special)
assert set(general) | set(special) == expected - reviews
assert all(r['independent_probes'] == 'passed' for r in general.values())
assert all(r['independent_algorithm_probe'] == 'passed' for r in special.values())
history_report = batch/'malformed-patch-diagnostic-recheck/validation-002.json'
history = read(history_report)
assert history['complete'] and len(history['runs']) == 20
for key, row in {**general, **special}.items():
    assert row['raw_status'] == raw[key]['raw']['outcome']['status']
    if key[0] == 'review-loop/merged-json-history':
        repair = row['diagnostic_repair']
        assert repair['exact_public_project_match'] and repair['independent_diagnostic_probe_agrees']
        assert repair['corrected_report_sha256'] == hashlib.sha256(history_report.read_bytes()).hexdigest()
        statuses[key] = repair['corrected_status']

summary = {c['id']: {arm: {'runs': 10,
    'reached': sum(statuses[c['id'], arm, n] == 'reached' for n in range(1, 11)),
    'missed': sum(statuses[c['id'], arm, n] == 'missed' for n in range(1, 11)), 'errors': 0}
    for arm in ('without', 'with')} for c in designation['cases']}
failures = [{'case': c, 'without_reached': arms['without']['reached'], 'runs': 10}
            for c, arms in summary.items() if arms['without']['reached'] > 6]
assert failures == [{'case': prefix_name, 'without_reached': 9, 'runs': 10}]
record = {'kind': 'Completed historical 200-call evidence audit; failed candidate set preserved',
    'checked_at': datetime.now(timezone.utc).isoformat(), 'complete': True,
    'model_calls': 200, 'new_model_calls_in_audit': 0, 'sources_unchanged': False,
    'source_content_assessment': 'All 272 declared sources unchanged; sole generated cache verified. Raw false flag preserved.',
    'errors': 0, 'raw_grades_replayed': 200, 'independent_implementation_projects': 100,
    'review_public_replies_audited': 100, 'review_projects_unchanged': 100,
    'corrected_summary': summary, 'difficulty_failures': failures,
    'validation_passed': False, 'independent_review_passed': False,
    'reason': 'Prefix code exceeds the difficulty ceiling and is retired. This batch also retains a false source flag; it does not qualify the replacement set.',
    'evidence_sha256': hashes}
(batch/'completed-audit.json').write_text(json.dumps(record, indent=2)+'\n')
print(json.dumps({'complete': True, 'validation_passed': False, 'summary': summary}, indent=2))
