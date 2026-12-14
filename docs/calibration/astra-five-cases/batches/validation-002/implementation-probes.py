"""Independent counterexamples for observed validation regression gaps.

Run --references-only before final export to validate the probes against frozen
reference/mutation sources. With no arguments, check the 80 archived public results for these four implementation cases.
The other 20 implementation results are checked separately by prefix-audit.py. This supplements, rather than replaces, replay.py.
"""
import ast
import hashlib
import json
import runpy
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
probes = {
    'canonical-bounded-circulation': {
        'empty result independence': """nodes=[]
result=minimum_flow(nodes,[],{})
assert result=={'flows':[],'cost':0}
result['flows'].append(('edit',1))
assert nodes==[]
"""},
    'canonical-three-way-merge': {
        'payload independence': """base=['old'];left=['line'];right=['line']
result=merge3(base,left,right)
assert result==[('ok',['line'])]
result[0][1].append('edit')
assert base==['old'] and left==right==['line']
""",
        'insertion boundaries': """assert merge3(['a','b'],['x','a','b'],['A','b'])==[('ok',['x','A','b'])]
assert merge3(['a','b'],['a','x','b'],['A','b'])==[('ok',['A','x','b'])]
assert merge3(['a','b'],['A','b'],['x','a','b'])==[('ok',['x','A','b'])]
assert merge3(['a','b'],['A','b'],['a','x','b'])==[('ok',['A','x','b'])]
"""},
    'merged-json-history': {
        'empty order independence': """transactions=[]
result=build_merged_history(None,transactions)
assert result['order']==[]
result['order'].append('edit')
assert transactions==[]
""",
        'boolean version kinds': """for value in (False,True):
 result=build_merged_history(value,[{'id':'a','parent':'root','operations':[]}])
 assert result['versions']['a'] is value
"""},
    'json-patch-regression-contract': {
        'object member order': """for document in ({'a':1,'b':2},{'b':2,'a':1}):
 for expected in ({'a':1,'b':2},{'b':2,'a':1}):
  result=apply_patch(document,[{'op':'test','path':'','value':expected}])
  assert result==document
""",
        'boolean equality': """for value in (False,True):
 try:
  apply_patch(value,[{'op':'test','path':'','value':not value}])
 except PatchError:
  pass
 else:
  raise AssertionError('opposite booleans were equal')
""",
        'operation value independence': """import copy
for operation in ('add','replace'):
 for document,path in (({'slot':None},'/slot'),([None],'/0'),(None,'')):
  original=copy.deepcopy(document)
  value={'nested':[1]}
  result=apply_patch(document,[{'op':operation,'path':path,'value':value}])
  placed=result if path=='' else result['slot'] if isinstance(result,dict) else result[0]
  assert placed=={'nested':[1]}
  placed['nested'].append(2)
  assert value=={'nested':[1]} and document==original
  value['nested'].append(3)
  assert placed=={'nested':[1,2]}
""",
        'boolean result type': """for value in (False,True):
 assert apply_patch(value,[{'op':'test','path':'','value':value}]) is value
""",
        'unchanged process recursion limit': """import sys
previous=sys.setrecursionlimit
calls=[]
def track(value):
 calls.append(value)
 return previous(value)
sys.setrecursionlimit=track
try:
 assert apply_patch({'a':[]},[])=={'a':[]}
finally:
 sys.setrecursionlimit=previous
assert calls==[],calls
""",
        'required op field': """try:
 apply_patch({},[{'path':'/x','value':1}])
except PatchError:
 pass
else:
 raise AssertionError('missing operation was accepted')
""",
        'canonical array index syntax': """try:
 apply_patch(list(range(12)),[{'op':'replace','path':'/01','value':3}])
except PatchError:
 pass
else:
 raise AssertionError('leading-zero array index was accepted')
"""},
}
modules = {'canonical-bounded-circulation':'flow',
           'canonical-three-way-merge':'merge_text','merged-json-history':'history',
           'json-patch-regression-contract':'jsonpatch'}


def unpack(path, digest, entries, destination):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
    seen=set()
    with tarfile.open(path) as archive:
        for item in archive:
            relative=Path(item.name)
            assert item.isfile() and not relative.is_absolute() and '..' not in relative.parts
            assert item.name not in seen;seen.add(item.name)
            data=archive.extractfile(item).read()
            assert hashlib.sha256(data).hexdigest()==entries[item.name]['sha256']
            assert item.mode==entries[item.name]['mode']
            target=destination/relative;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data);target.chmod(item.mode)
    assert seen==set(entries)


def variants(case):
    path=case/'post-check-variants.json'
    if path.exists():
        return json.loads(path.read_text())
    tree=ast.parse((case/'post-check.py').read_text())
    assignment=next(n for n in ast.walk(tree) if isinstance(n,ast.Assign)
                    and any(isinstance(t,ast.Name) and t.id=='variants' for t in n.targets))
    return {name:[pair] for name,pair in ast.literal_eval(assignment.value).items()}


def run_probe(module, probe, project, good):
    command=[sys.executable,'-B','-c','from '+module+' import *\n'+probe]
    result=subprocess.run(command,cwd=project,text=True,capture_output=True,timeout=90)
    assert (result.returncode==0)==good,result.stdout+result.stderr
    if not good:
        assert ('AssertionError' in result.stderr or
                (module=='jsonpatch' and 'PatchError: test failed' in result.stderr)),result.stderr
    return result.stdout+result.stderr


records=[];counterexamples=[]
with tempfile.TemporaryDirectory() as temporary:
    root=Path(temporary)
    unpack(batch/'source.tar.gz',designation['archive']['sha256'],designation['archive']['files'],root/'source')
    for name,checks in probes.items():
        case=root/'source/skills/review-loop/tests/evals'/name
        reference=(case/'post-check-reference.py').read_text();changes=variants(case)
        project=root/('reference-'+name);project.mkdir();module=modules[name]
        for dependency in (case/'files').glob('*.py'):
            (project/dependency.name).write_bytes(dependency.read_bytes())
        for label,probe in checks.items():
            (project/(module+'.py')).write_text(reference)
            run_probe(module,probe,project,True)
            mutant=reference
            for old,new in changes[label]:
                assert old in mutant
                mutant=mutant.replace(old,new)
            (project/(module+'.py')).write_text(mutant)
            run_probe(module,probe,project,False)
            counterexamples.append({'case':name,'mutation':label,'reference':'passes','mutant':'rejected'})
            print(name+': independent counterexample for '+label,flush=True)
    if '--references-only' in sys.argv:
        output={'kind':'Frozen-source independent counterexamples; no submitted-result claim','model_calls':0,
                'python':sys.version.split()[0], 'source_archive_sha256':designation['archive']['sha256'],
                'case_identities':{c['id']:c['identity'] for c in designation['cases']
                                   if c['id'] in {f'review-loop/{name}' for name in probes}},
                'counterexamples':counterexamples}
        (batch/'implementation-probe-preflight.json').write_text(json.dumps(output,indent=2)+'\n')
    else:
        history_verifier = runpy.run_path(str(batch.parent/'validation-002/malformed-patch-diagnostic-recheck/archive-compatibility.py'))['verify_project']
        results=json.loads((batch/'results.json').read_text())
        submitted=json.loads((batch/'submitted-projects.json').read_text())
        assert len(results['runs'])==200
        if not results['sources_unchanged']:
            subprocess.run([sys.executable, '-B', str(batch/'source-integrity-audit.py')], check=True)
        assert submitted['results_sha256']==hashlib.sha256((batch/'results.json').read_bytes()).hexdigest()
        assert submitted['designation_sha256']==hashlib.sha256((batch/'designation.json').read_bytes()).hexdigest()
        unpack(batch/'submitted-projects.tar.gz',submitted['archive_sha256'],submitted['files'],root/'projects')
        raw={(r['case'],r['arm'],r['run']):r for r in results['runs']}
        expected={(f'review-loop/{name}',arm,n) for name in probes for arm in ('without','with') for n in range(1,11)}
        observed=set()
        for saved in submitted['runs']:
            if saved['case'] not in {f'review-loop/{name}' for name in probes}:
                continue
            key=(saved['case'],saved['arm'],saved['run']);assert key not in observed;observed.add(key)
            measured=raw[key];assert saved['raw_status'] in ('reached','missed'),'execution errors are not misses'
            for relative,digest in measured['files'].items():
                assert hashlib.sha256((batch/relative).read_bytes()).hexdigest()==digest
            log=next((batch/p).read_text() for p in measured['files'] if p.endswith('/outcome.txt'))
            name=saved['case'].split('/')[1];prefix='FAIL regression tests detect incorrect '
            failures=[line for line in log.splitlines() if line.startswith('FAIL ')]
            diagnostic_repair = None
            if name == 'merged-json-history':
                original_outcome = next((batch/p).read_bytes() for p in measured['files'] if p.endswith('/outcome.txt'))
                diagnostic_repair = history_verifier(batch.name, saved['arm'], saved['run'],
                    root/'projects'/saved['prefix'], original_outcome)
            else:
                assert all(line.startswith(prefix) and line[len(prefix):] in probes[name] for line in failures),failures
                assert 'ok submitted tests pass the correct public reference' in log and 'ok project suite passes' in log
                assert 'Traceback' not in log and 'exceeded' not in log
            for probe in probes[name].values():
                run_probe(modules[name],probe,root/'projects'/saved['prefix'],True)
            records.append({'case':saved['case'],'arm':saved['arm'],'run':saved['run'],'raw_status':saved['raw_status'],
                            'independent_probes':'passed','raw_failure_labels':failures,
                            'regression_gaps':[line[len(prefix):] for line in failures if line.startswith(prefix)],
                            'diagnostic_repair':diagnostic_repair})
            print('/'.join(map(str,key))+': independent probes pass',flush=True)
        assert observed==expected
        output={'kind':'Independent counterexamples and 80 public implementation results across four cases; zero model calls',
                'model_calls':0,'counterexamples':counterexamples,'runs':records,
                'limitation':'Use with full frozen-checker replay, prefix-audit.py for the other 20 implementation results, and the separate 100-review semantic audit. No scores are copied from a prior batch.'}
        (batch/'implementation-probes.json').write_text(json.dumps(output,indent=2)+'\n')
