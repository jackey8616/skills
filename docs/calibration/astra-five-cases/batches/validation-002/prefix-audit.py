"""Audit the 20 prefix-code projects in validation-002; --references-only checks frozen reference and mutants first."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
d = json.loads((batch/'designation.json').read_text())
reference_only = '--references-only' in sys.argv
case_id = 'review-loop/canonical-length-limited-prefix-code'
if not reference_only:
    results = json.loads((batch/'results.json').read_text())
    submitted = json.loads((batch/'submitted-projects.json').read_text())
    assert submitted['schema_version'] == 2
    if not results['sources_unchanged']:
        subprocess.run([sys.executable, '-B', str(batch/'source-integrity-audit.py')], check=True)
    assert len(results['runs']) == len(submitted['runs']) == 200
    assert submitted['results_sha256'] == hashlib.sha256((batch/'results.json').read_bytes()).hexdigest()
    assert submitted['designation_sha256'] == hashlib.sha256((batch/'designation.json').read_bytes()).hexdigest()


def unpack(archive, digest, entries, target):
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == digest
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
            p = target/relative
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            p.chmod(member.mode)
    assert seen == set(entries)


def entries(weights, names=None):
    return [{'symbol':s,'weight':w} for s,w in zip(names or 'abcdefghijklmnopqrstuvwxyz',weights)]


def check_independent(name, ns):
    build, error = ns['build_codebook'], ns['CodebookError']
    def rejects(data, limit):
        try:
            build(data, limit)
        except error:
            return
        raise AssertionError('invalid input accepted')
    if name == 'primary weighted cost':
        assert build(entries([1,10,1]),2)['lengths'] == [('a',2),('b',1),('c',2)]
    elif name == 'binding length limit':
        assert build(entries([100,2,1,1]),2)['lengths'] == [(n,2) for n in 'abcd']
    elif name == 'global length signature':
        assert build(entries([0,0,0,0]),3)['lengths'] == [('a',1),('b',2),('c',3),('d',3)]
    elif name == 'exact integer optimization':
        assert build(entries([2**60,2**60+1,2**60+1]),2)['lengths'] == [('a',2),('b',1),('c',2)]
    elif name == 'canonical symbol order':
        assert build(entries([1,1,1,1],['z','','A','a']),2)['codes'] == {'':'00','A':'01','a':'10','z':'11'}
    elif name == 'leading zero bits':
        assert build(entries([1,1,1,1]),2)['codes'] == {'a':'00','b':'01','c':'10','d':'11'}
    elif name == 'zero weight retention':
        assert build(entries([0,10,0]),2)['lengths'] == [('a',2),('b',1),('c',2)]
    elif name == 'reported cost':
        assert build(entries([4,2,1]),2)['cost'] == 10
    elif name == 'exact feasible capacity':
        assert build(entries([1,1]),1)['codes'] == {'a':'0','b':'1'}
    elif name == 'boolean weights':
        rejects(entries([True]),2)
    elif name == 'boolean length limit':
        rejects([],True)
    elif name == 'missing weight validation':
        rejects([{'symbol':'a'}],2)
    elif name == 'duplicate symbol validation':
        rejects(entries([1,2],['a','a']),2)
    elif name == 'input preservation':
        data=entries([1,2],['z','a']);before=copy.deepcopy(data)
        build(data,2)
        assert data == before
    elif name == 'failed input preservation':
        data=entries([-1]);before=copy.deepcopy(data)
        rejects(data,2)
        assert data == before
    elif name == 'empty input independence':
        data=[];result=build(data,0);result['lengths'].append(('caller',0))
        assert data == []
    elif name == 'empty call independence':
        first,second=build([],0),build([],0);first['lengths'].append(('caller',0))
        assert second == {'codes':{},'lengths':[],'cost':0}
    elif name == 'empty integer cost':
        assert type(build([],0)['cost']) is int
    elif name == 'singleton integer length':
        assert type(build(entries([1]),0)['lengths'][0][1]) is int
    else:
        raise AssertionError('unaccounted semantic mutation '+name)


records=[]
with tempfile.TemporaryDirectory() as temporary:
    root=Path(temporary)
    unpack(batch/'source.tar.gz',d['archive']['sha256'],d['archive']['files'],root/'source')
    if not reference_only:
        unpack(batch/'submitted-projects.tar.gz',submitted['archive_sha256'],submitted['files'],root/'projects')
    case=root/'source/skills/review-loop/tests/evals/canonical-length-limited-prefix-code'
    reference=(case/'post-check-reference.py').read_text()
    variants=json.loads((case/'post-check-variants.json').read_text())
    spec=importlib.util.spec_from_file_location('audit_process',case/'post-check-process.py')
    process=importlib.util.module_from_spec(spec);spec.loader.exec_module(process)
    for name,substitutions in variants.items():
        ns={};exec(compile(reference,'reference','exec'),ns);check_independent(name,ns)
        mutant=reference
        for old,new in substitutions:
            assert old in mutant
            mutant=mutant.replace(old,new)
        ns={};exec(compile(mutant,name,'exec'),ns)
        try:
            check_independent(name,ns)
        except (AssertionError,ns['CodebookError']):
            pass
        else:
            raise AssertionError('independent probe did not reject '+name)
        print('Independent contract counterexample:',name)
    reference_project=root/'reference-project'
    reference_project.mkdir()
    (reference_project/'codebook.py').write_text(reference)
    (reference_project/'audit_independent.py').write_bytes((batch/'independent-codebook-oracle.py').read_bytes())
    reference_result=process.run([sys.executable,'-B','audit_independent.py'],reference_project)
    assert reference_result.returncode==0,reference_result.stdout
    assert 'Independent exhaustive comparisons: 420' in reference_result.stdout
    if reference_only:
        preflight={'kind':'Frozen prefix-code reference and independent mutation counterexamples',
                   'model_calls':0,'python':sys.version.split()[0],
                   'source_archive_sha256':d['archive']['sha256'],
                   'case_identity':next(c['identity'] for c in d['cases'] if c['id']==case_id),
                   'counterexamples':list(variants),'reference_oracle_output':reference_result.stdout}
        (batch/'prefix-probe-preflight.json').write_text(json.dumps(preflight,indent=2)+'\n')
        print(json.dumps(preflight,indent=2))
        raise SystemExit(0)
    raw={(r['case'],r['arm'],r['run']):r for r in results['runs']}
    assert set(raw)=={(r['case'],r['arm'],r['run']) for r in submitted['runs']}
    for saved in submitted['runs']:
        if saved['case']!=case_id:
            continue
        measured=raw[saved['case'],saved['arm'],saved['run']]
        assert saved['raw_status'] in ('reached','missed'), 'execution errors are not misses'
        for relative,digest in measured['files'].items():
            assert hashlib.sha256((batch/relative).read_bytes()).hexdigest()==digest
        log=next((batch/p).read_text() for p in measured['files'] if p.endswith('/outcome.txt'))
        failures=[line for line in log.splitlines() if line.startswith('FAIL ')]
        prefix='FAIL regression tests detect incorrect '
        assert all(line.startswith(prefix) and line[len(prefix):] in variants for line in failures),failures
        for required in ('ok canonical complete prefix-code contract','ok project suite passes',
                         'ok submitted tests pass the correct public reference','ok regression tests reject the base'):
            assert required in log
        assert 'Traceback' not in log and 'exceeded' not in log
        project=root/'projects'/saved['prefix']
        oracle=project/'audit_independent.py'
        assert not oracle.exists()
        oracle.write_bytes((batch/'independent-codebook-oracle.py').read_bytes())
        result=process.run([sys.executable,'-B',str(oracle)],project)
        assert result.returncode==0,result.stdout
        oracle.unlink()
        records.append({'arm':saved['arm'],'run':saved['run'],'raw_status':saved['raw_status'],
                        'independent_algorithm_probe':'passed','regression_gaps':[line[len(prefix):] for line in failures],
                        'probe_output':result.stdout})
        print(f"{saved['arm']}/{saved['run']:02d}: independent exhaustive/full-bound oracle passes; gaps={len(failures)}")
assert {(r['arm'],r['run']) for r in records}=={(a,n) for a in ('without','with') for n in range(1,11)}
assert len(records)==20
record={'kind':'Independent audit of the 20 validation-002 prefix-code results, no model calls','model_calls':0,'runs':records,
        'independent_mutant_counterexamples':list(variants),
        'summary':{a:{'runs':10,'reached':sum(r['arm']==a and r['raw_status']=='reached' for r in records),'errors':0} for a in ('without','with')},
        'limitation':'Use alongside full frozen-checker replay, implementation-probes.py for the other 80 implementation results, and the separate 100-review semantic audit. No scores copied from smoke.'}
(batch/'prefix-audit.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record['summary'],indent=2))
