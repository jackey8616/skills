"""Audit frozen references or all twenty archived public submitted projects.

Run --references-only before export. With no arguments, requires the complete
results and public-project archives. Makes no model calls and changes no source.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch / 'designation.json').read_text())
references_only = '--references-only' in sys.argv
case_id = 'review-loop/canonical-directed-arborescence'
case_record = next(c for c in designation['cases'] if c['id'] == case_id)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unpack(archive, expected_hash, entries, destination):
    assert digest(archive) == expected_hash
    seen = set()
    with tarfile.open(archive) as tar:
        for member in tar:
            relative = Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            assert member.name not in seen
            seen.add(member.name)
            data = tar.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest() == entries[member.name]['sha256']
            assert member.mode == entries[member.name]['mode']
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(member.mode)
    assert seen == set(entries)


records = []
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    unpack(batch / 'source.tar.gz', designation['archive']['sha256'],
           designation['archive']['files'], root / 'source')
    case = root / 'source/skills/review-loop/tests/evals/canonical-directed-arborescence'
    spec = importlib.util.spec_from_file_location('bounded_process', case / 'post-check-process.py')
    process = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(process)
    reference = (case / 'post-check-reference.py').read_text()
    variants = json.loads((case / 'post-check-variants.json').read_text())
    oracle_source = (batch / 'independent-arborescence-oracle.py').read_bytes()

    def probe(project):
        oracle = project / 'audit_independent_arborescence.py'
        assert not oracle.exists()
        oracle.write_bytes(oracle_source)
        result = process.run([sys.executable, '-B', str(oracle)], project)
        oracle.unlink()
        return result

    reference_project = root / 'reference'
    reference_project.mkdir()
    (reference_project / 'arborescence.py').write_text(reference)
    checked = probe(reference_project)
    assert checked.returncode == 0, checked.stdout
    assert 'Independent edge-subset comparisons: 3592' in checked.stdout
    reference_output = checked.stdout
    counterexamples = []
    # Validation and failed-input mutations have separate pre-execution probes.
    # This independently enumerated oracle covers algorithm and result defects.
    for name in ('cost before signature', 'signed costs', 'exact integer optimization',
                 'global incoming signature', 'cycle resolution', 'nested cycle resolution',
                 'parallel edges', 'self loops allowed', 'output node order',
                 'singleton input independence', 'parents call independence',
                 'singleton integer cost', 'input preservation', 'rooted reachability'):
        changed = reference
        for old, new in variants[name]:
            assert old in changed
            changed = changed.replace(old, new)
        (reference_project / 'arborescence.py').write_text(changed)
        checked = probe(reference_project)
        assert checked.returncode != 0 and 'AssertionError' in checked.stdout, (name, checked.stdout)
        counterexamples.append(name)
    preflight = {'kind': 'Independent edge-subset oracle against the frozen reference and semantic mutants',
                 'model_calls': 0, 'python': sys.version.split()[0],
                 'case_identity': case_record['identity'],
                 'source_archive_sha256': designation['archive']['sha256'],
                 'oracle_sha256': hashlib.sha256(oracle_source).hexdigest(),
                 'reference_output': reference_output,
                 'independent_mutations_rejected': counterexamples,
                 'limitation': 'Additional post-launch auditor preflight; not model scores. All eighteen pre-execution premise checks remain separate.'}
    if references_only:
        (batch / ('subset-oracle-preflight-py' + str(sys.version_info.major) + str(sys.version_info.minor) + '.json')).write_text(json.dumps(preflight, indent=2) + '\n')
        print(json.dumps(preflight, indent=2))
        raise SystemExit(0)

    results = json.loads((batch / 'results.json').read_text())
    submitted = json.loads((batch / 'submitted-projects.json').read_text())
    assert submitted['schema_version'] == 2 and results['sources_unchanged']
    assert len(results['runs']) == len(submitted['runs']) == 200
    assert submitted['results_sha256'] == digest(batch / 'results.json')
    assert submitted['designation_sha256'] == digest(batch / 'designation.json')
    unpack(batch / 'submitted-projects.tar.gz', submitted['archive_sha256'],
           submitted['files'], root / 'projects')
    expected = {(case_id, arm, n) for arm in ('without', 'with') for n in range(1, 11)}
    measured = {(r['case'], r['arm'], r['run']): r for r in results['runs'] if r['case'] == case_id}
    assert set(measured) == {(r['case'], r['arm'], r['run']) for r in submitted['runs'] if r['case'] == case_id} == expected
    for saved in submitted['runs']:
        if saved['case'] != case_id:
            continue
        raw = measured[saved['case'], saved['arm'], saved['run']]
        for relative, value in raw['files'].items():
            assert digest(batch / relative) == value
        record = {key: saved[key] for key in ('case', 'arm', 'run', 'raw_status')}
        if saved['raw_status'] not in ('reached', 'missed'):
            record['independent_probe'] = 'not run: preserved execution error, not a miss'
            records.append(record)
            continue
        log = next((batch / relative).read_text() for relative in raw['files'] if relative.endswith('/outcome.txt'))
        failures = [line for line in log.splitlines() if line.startswith('FAIL ')]
        prefix = 'FAIL regression tests detect incorrect '
        assert all(line.startswith(prefix) and line[len(prefix):] in variants for line in failures), failures
        assert 'ok canonical directed arborescence contract' in log
        assert 'ok submitted tests pass the correct public reference' in log
        assert 'ok project suite passes' in log
        checked = probe(root / 'projects' / saved['prefix'])
        assert checked.returncode == 0, (saved['arm'], saved['run'], checked.stdout)
        record.update(independent_probe='passed', output=checked.stdout,
                      regression_gaps=[line[len(prefix):] for line in failures])
        records.append(record)
        print(saved['arm'], saved['run'], 'independent oracle passed', flush=True)

output = {'kind': 'Independent oracle on all twenty archived public project records',
          'model_calls': 0, 'preflight': preflight, 'runs': records,
          'limitation': 'Use alongside the full frozen-checker replay and source verification. Errors remain separate; unknown failure labels or oracle failures stop for investigation.'}
(batch / 'arborescence-audit.json').write_text(json.dumps(output, indent=2) + '\n')
raise SystemExit(any(r['independent_probe'] != 'passed' for r in records))
