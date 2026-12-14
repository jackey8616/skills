"""Integrate completed public evidence; never claim independent review PASS.

Run only after export, project archives and the final offline auditors finish.
This checks their coverage and evidence bindings; it does not replace them.
"""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

batch = Path(__file__).resolve().parent
repo = batch.parents[4]
sys.path.insert(0, str(repo/'evaluator'))
from eval_runner.core import identity, manifest

evidence = {}


def read(path):
    path = Path(path)
    evidence[str(path.relative_to(batch)) if path.is_relative_to(batch)
             else str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return json.loads(path.read_text())


def keyed(rows):
    result = {(r['case'], r['arm'], r['run']): r for r in rows}
    assert len(result) == len(rows), 'Duplicate run identities'
    return result


designation = read(batch/'designation.json')
results = read(batch/'results.json')
assert results['sources_unchanged'] is True
assert results['model'] == designation['model'] == 'gpt-6.3-astra'
assert results['vendor_version'] == designation['vendor_version'] == 'codex-cli 0.177.1'
assert designation['runs_per_arm'] == 10
cases = {c['id']: c for c in designation['cases']}
assert len(cases) == 10
expected = {(c, a, n) for c in cases for a in ('without', 'with') for n in range(1, 11)}
raw = keyed(results['runs'])
assert set(raw) == expected
for row in raw.values():
    assert row['raw']['outcome']['status'] in ('reached', 'missed'), 'Execution error is not a miss'
    for relative, digest in row['files'].items():
        assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest

submitted = read(batch/'submitted-projects.json')
assert submitted['results_sha256'] == evidence['results.json']
assert submitted['designation_sha256'] == evidence['designation.json']
assert hashlib.sha256((batch/'submitted-projects.tar.gz').read_bytes()).hexdigest() == submitted['archive_sha256']
assert set(keyed(submitted['runs'])) == expected
replayed = keyed(read(batch/'replay.json')['runs'])
assert set(replayed) == expected
for key, row in replayed.items():
    assert row['agrees_with_raw'] is True
    assert row['replay_status'] == row['raw_status'] == raw[key]['raw']['outcome']['status']

review_keys = {k for k in expected if k[0].startswith('test-first-code-review/')}
implementation_keys = expected - review_keys
projects = read(batch/'review-project-audit.json')
assert projects['complete'] and set(keyed(projects['runs'])) == review_keys
assert all(r['project_regular_files_unchanged'] for r in projects['runs'])
semantic = read(batch/'review-semantic-audit.json')
assert semantic['complete'] and set(keyed(semantic['runs'])) == review_keys
for relative, digest in semantic['components'].items():
    assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest
assert hashlib.sha256((batch/'review-project-progress.json').read_bytes()).hexdigest() == semantic['project_comparison_sha256']
for row in semantic['runs']:
    key = row['case'], row['arm'], row['run']
    assert row['review_status'] == row['replayed_status']
    reply = next(batch/p for p in raw[key]['files'] if p.endswith('/reply.md'))
    outcome = next(batch/p for p in raw[key]['files'] if p.endswith('/outcome.txt'))
    assert hashlib.sha256(reply.read_bytes()).hexdigest() == row['public_reply_sha256']
    assert hashlib.sha256(outcome.read_bytes()).hexdigest() == row['outcome_sha256']

implementation = read(batch/'implementation-probes.json')
arborescence = read(batch/'arborescence-audit.json')
general = keyed(implementation['runs'])
arbo = keyed(arborescence['runs'])
assert len(general) == 80 and len(arbo) == 20
assert not (set(general) & set(arbo)) and set(general) | set(arbo) == implementation_keys
assert all(r['independent_probes'] == 'passed' for r in general.values())
assert all(r['independent_probe'] == 'passed' for r in arbo.values())
for key, row in {**general, **arbo}.items():
    assert row['raw_status'] == raw[key]['raw']['outcome']['status']

repairs = {
    'review-loop/merged-json-history': batch.parent/'validation-002/malformed-patch-diagnostic-recheck',
    'test-first-code-review/batch-patch-with-index-gap': batch/'combined-index-range-recheck',
    'test-first-code-review/history-summary-with-empty-order-gap': batch/'empty-cross-call-sharing-recheck',
}
current_identities = {}
for name, original in cases.items():
    skill, case = name.split('/')
    current = repo/'skills'/skill/'tests/evals'/case
    current_identities[name] = identity(manifest(current))
    if name in repairs:
        repair = repairs[name]
        repaired = read(repair/'designation.json')
        for relative, digest in repaired['files'].items():
            assert hashlib.sha256((repair/relative).read_bytes()).hexdigest() == digest
        assert current_identities[name] == repaired['corrected_case_identity']
        assert identity(manifest(repair/'case')) == current_identities[name]
        changed = set(repaired['changed_case_files'])
        for relative, entry in original['files'].items():
            if relative not in changed:
                assert manifest(current)[relative] == entry
    else:
        assert current_identities[name] == original['identity']
for row in semantic['runs']:
    assert row['corrected_case_identity'] == current_identities[row['case']]
case_prefixes = [f'skills/{name.split("/")[0]}/tests/evals/{name.split("/")[1]}/'
                 for name in cases]
for relative, entry in designation['archive']['files'].items():
    if not any(relative.startswith(prefix) for prefix in case_prefixes):
        source = repo/relative
        assert hashlib.sha256(source.read_bytes()).hexdigest() == entry['sha256']
        assert source.stat().st_mode & 0o777 == entry['mode']

history_name = 'review-loop/merged-json-history'
history = read(repairs[history_name]/'validation-003.json')
assert history['complete'] and history['corrected_case_identity'] == current_identities[history_name]
assert {(r['arm'], r['run']) for r in history['runs']} == {(a, n) for a in ('without', 'with') for n in range(1, 11)}
assert history['repair_designation_sha256'] == hashlib.sha256((repairs[history_name]/'designation.json').read_bytes()).hexdigest()
for row in history['runs']:
    key = history_name, row['arm'], row['run']
    assert row['original_project_unchanged']
    assert general[key]['diagnostic_repair'] is not None
    outcome = next(batch/p for p in raw[key]['files'] if p.endswith('/outcome.txt'))
    assert hashlib.sha256(outcome.read_bytes()).hexdigest() == row['outcome_sha256']
    prefix = f'{history_name}/{row["arm"]}/{row["run"]:02d}/'
    archived = {p[len(prefix):]:entry for p, entry in submitted['files'].items() if p.startswith(prefix)}
    assert archived == row['public_project_files']

active = {f'{p.parents[3].name}/{p.parent.name}' for p in (repo/'skills').glob('*/tests/evals/*/baseline-prompt.md')
          if (p.parent/'post-check.sh').is_file()}
assert active == set(cases)
assert Counter(c.split('/')[0] for c in active) == {'review-loop': 5, 'test-first-code-review': 5}
scope = read(batch.parents[1]/'scope-audit.json')
base = scope['base']
original_paths = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', base, '--', 'skills'], cwd=repo, text=True).splitlines()
original_covered = {Path(p).parts[1] for p in original_paths if p.endswith('/baseline-prompt.md')
                    and str(Path(p).with_name('post-check.sh')) in original_paths}
assert original_covered == {'review-loop', 'test-first-code-review'}
changed_paths = subprocess.check_output(['git', 'diff', '--name-only', base, '--', 'skills'], cwd=repo, text=True).splitlines()
changed_paths += subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard', '--', 'skills'], cwd=repo, text=True).splitlines()
assert {Path(p).parts[1] for p in changed_paths} <= original_covered
mix = Counter()
for name in active:
    if name.startswith('test-first-code-review/'):
        text = (repo/'skills/test-first-code-review/tests/evals'/name.split('/')[1]/'graders/01-verdict.md').read_text()
        verdict = 'fault' if "pattern: '^DOES NOT MEET[.]?$'" in text else 'positive'
        assert verdict == 'fault' or "pattern: '^MEETS[.]?$'" in text
        mix[verdict] += 1
assert mix == {'positive': 3, 'fault': 2}

statuses = {key: row['raw']['outcome']['status'] for key, row in raw.items()}
statuses.update({(r['case'], r['arm'], r['run']): r['review_status'] for r in semantic['runs']})
statuses.update({(history_name, r['arm'], r['run']): r['corrected_status'] for r in history['runs']})
summary = {case: {arm: {'runs': 10,
    'reached': sum(statuses[case, arm, n] == 'reached' for n in range(1, 11)),
    'missed': sum(statuses[case, arm, n] == 'missed' for n in range(1, 11)), 'errors': 0}
    for arm in ('without', 'with')} for case in cases}
assert all(v in ('reached', 'missed') for v in statuses.values())
failures = [{'case': c, 'without_reached': arms['without']['reached'], 'runs': 10}
            for c, arms in summary.items() if arms['without']['reached'] > 6]
record = {'kind': 'Complete final-batch evidence integration; independent review remains separate',
    'checked_at': datetime.now(timezone.utc).isoformat(), 'complete': True,
    'model_calls': 200, 'new_model_calls_in_audit': 0, 'sources_unchanged': True,
    'errors': 0, 'raw_grades_replayed': 200, 'independent_implementation_projects': 100,
    'review_public_replies_audited': 100, 'review_projects_unchanged': 100,
    'current_case_identities': current_identities, 'corrected_summary': summary,
    'difficulty_failures': failures, 'validation_passed': not failures,
    'independent_review_passed': False, 'evidence_sha256': evidence,
    'limitation': 'This integrates verified benchmark evidence. It is not a review-loop PASS, and does not mark the overall goal complete.'}
(batch/'completed-audit.json').write_text(json.dumps(record, indent=2)+'\n')
print(json.dumps({'validation_passed': not failures, 'summary': summary}, indent=2))
raise SystemExit(bool(failures))
