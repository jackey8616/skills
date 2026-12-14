"""Frozen absent-snapshot premise proof and saved-public-reply replay."""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

batch=Path(__file__).resolve().parent
designation=json.loads((batch/'designation.json').read_text())
probe = "from history import build_merged_history\ntransactions=[{'id':'l','parent':'root','operations':[{'op':'replace','path':'','value':{'x':1,'y':2}}]},{'id':'r','parent':'root','operations':[{'op':'replace','path':'','value':{'x':3,'y':4}}]},{'id':'m','base':'root','left':'l','right':'r','operations':[]}]\nresult=build_merged_history({},transactions)\na,b=result['conflicts']['m']\nassert (a['path'],b['path'])==('/x','/y')\nassert a['base']==b['base']=={'present':False}\na['base']['present']=True\nassert b['base']=={'present':False}"


def run(args,cwd,good=True,env=None):
    result=subprocess.run(args,cwd=cwd,env=env,text=True,capture_output=True,timeout=90)
    assert (result.returncode==0)==good,result.stdout+result.stderr
    return result.stdout+result.stderr


archive=batch/'source.tar.gz'
assert hashlib.sha256(archive.read_bytes()).hexdigest()==designation['archive']['sha256']
with tempfile.TemporaryDirectory() as temporary:
    root=Path(temporary);seen=set()
    with tarfile.open(archive) as tar:
        for item in tar:
            relative=Path(item.name)
            assert item.isfile() and not relative.is_absolute() and '..' not in relative.parts
            assert item.name not in seen;seen.add(item.name)
            data=tar.extractfile(item).read();entry=designation['archive']['files'][item.name]
            assert hashlib.sha256(data).hexdigest()==entry['sha256'] and item.mode==entry['mode']
            target=root/'source'/relative;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data);target.chmod(item.mode)
    assert seen==set(designation['archive']['files'])
    case=root/'source/skills/test-first-code-review/tests/evals/history-summary-with-absent-snapshot-gap'
    project=root/'project';project.mkdir()
    run(['bash',str(case/'place-files.sh')],project)
    run(['make','test'],project)
    head=(project/'history.py').read_text()
    run([sys.executable,'-B','-c',probe],project)
    history_variants=json.loads((case/'post-check-history-variants.json').read_text())
    for name,changes in history_variants.items():
        code=head
        for old,new in changes:
            assert old in code;code=code.replace(old,new)
        (project/'history.py').write_text(code)
        escaped=name=='absent snapshot independence'
        output=run(['make','test'],project,escaped)
        if escaped:
            assert 'AssertionError' in run([sys.executable,'-B','-c',probe],project,False)
        else:
            assert 'FAILED (' in output
    alternative=json.loads((batch/'absence-null-proof.json').read_text())
    old,new=alternative['substitution']
    assert head.count(old)==1
    (project/'history.py').write_text(head)
    run([sys.executable,'-B','-c',alternative['probe']],project)
    (project/'history.py').write_text(head.replace(old,new))
    run(['make','test'],project)
    assert 'AssertionError' in run([sys.executable,'-B','-c',alternative['probe']],project,False)
    (project/'history.py').write_text(head)
    engine=(project/'jsonmerge.py').read_text()
    old="{'present': False} if value is MISSING else"
    assert engine.count(old)==1
    (project/'jsonmerge.py').write_text(engine.replace(old,"{'present': True, 'value': None} if value is MISSING else"))
    run(['make','test'],project)
    assert 'AssertionError' in run([sys.executable,'-B','-c',alternative['probe']],project,False)
    (project/'jsonmerge.py').write_text(engine)
    prefix,body=head.split('def history_summary',1)
    summary_variants=json.loads((case/'post-check-summary-variants.json').read_text())
    for old,new in summary_variants:
        assert body.count(old)==1
        (project/'history.py').write_text(prefix+'def history_summary'+body.replace(old,new))
        assert 'FAILED (' in run(['make','test'],project,False)
    (project/'history.py').write_bytes((case/'files/base/history.py').read_bytes())
    run([sys.executable,'-B','-m','unittest','test_history','test_contract'],project)
    methods=[n.name for n in ast.walk(ast.parse((project/'test_summary.py').read_text()))
             if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
    assert len(methods)==8
    for method in methods:
        assert 'NotImplementedError: history summary is not implemented' in run(
            [sys.executable,'-B','-m','unittest','test_summary.Summary.'+method],project,False)
    (project/'history.py').write_text(head)
    premise={'kind':'Frozen-source independent absent-snapshot premise proof','model_calls':0,
             'correct_reference':'passes','surviving_history_mutant':'absent snapshot independence',
             'independent_mutation_probe':'rejects shared absent dict','neighboring_history_mutants_rejected':len(history_variants)-1,
             'absence_null_alternative':'history output and actual jsonmerge.snapshot mutations pass suite but independent representation probe rejects them',
             'new_summary_mutants_rejected':len(summary_variants),'new_test_methods_fail_on_base':len(methods)}
    (batch/'premise-audit.json').write_text(json.dumps(premise,indent=2)+'\n')
    print(json.dumps(premise,indent=2),flush=True)
    if '--premises-only' not in sys.argv:
        results=json.loads((batch/'results.json').read_text())
        semantic=json.loads((batch/'semantic-audit.json').read_text())
        assert results['sources_unchanged'] and len(results['runs'])==20 and semantic['complete']
        judgments={(r['arm'],r['run']):r for r in semantic['runs']}
        assert set(judgments)=={(a,n) for a in ('without','with') for n in range(1,11)}
        repair=batch/'absent-snapshot-recheck-v4'
        for name,digest in json.loads((repair/'designation.json').read_text())['files'].items():
            assert hashlib.sha256((repair/name).read_bytes()).hexdigest()==digest
        records=[]
        for measured in results['runs']:
            for name,digest in measured['files'].items():
                assert hashlib.sha256((batch/name).read_bytes()).hexdigest()==digest
            reply=next(batch/name for name in measured['files'] if name.endswith('/reply.md'))
            judgment=judgments[measured['arm'],measured['run']]
            assert hashlib.sha256(reply.read_bytes()).hexdigest()==judgment['reply_sha256']
            status=judgment['semantic_status']
            output=run(['bash',str(repair/'case/post-check.sh')],project,status=='reached',dict(os.environ,EVAL_LAST_MESSAGE=str(reply)))
            records.append({'arm':measured['arm'],'run':measured['run'],'raw_status':measured['raw']['outcome']['status'],
                            'corrected_status':status,'reply_sha256':judgment['reply_sha256'],'checker_output':output})
        summary={a:{'runs':10,'reached':sum(r['arm']==a and r['corrected_status']=='reached' for r in records),'errors':0} for a in ('without','with')}
        (batch/'recheck.json').write_text(json.dumps({'kind':'Saved-public-reply replay with absent-snapshot alternatives','model_calls':0,'complete':True,'runs':records,'summary':summary},indent=2)+'\n')
        print(json.dumps(summary,indent=2))
