"""Frozen single-absence premise proof; no model calls or private traces."""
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
    case=root/'source/skills/test-first-code-review/tests/evals/history-summary-with-single-absence-gap'
    project=root/'project';project.mkdir()
    run(['bash',str(case/'place-files.sh')],project)
    reference_output=run(['make','test'],project)
    assert 'Ran 19 tests' in reference_output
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
    old = 'conflicts[name] = observed'
    new = "for item in observed:\n            for role in ('base', 'left', 'right'):\n                if not item[role]['present']:\n                    item[role] = {'present': True, 'value': None}\n        conflicts[name] = observed"
    assert head.count(old)==1
    (project/'history.py').write_text(head.replace(old,new))
    assert 'FAILED (' in run(['make','test'],project,False)
    assert 'AssertionError' in run([sys.executable,'-B','-c',probe],project,False)
    (project/'history.py').write_text(head)
    engine=(project/'jsonmerge.py').read_text()
    old="{'present': False} if value is MISSING else"
    assert engine.count(old)==1
    (project/'jsonmerge.py').write_text(engine.replace(old,"{'present': True, 'value': None} if value is MISSING else"))
    assert 'FAILED (' in run(['make','test'],project,False)
    assert 'AssertionError' in run([sys.executable,'-B','-c',probe],project,False)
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
    assert len(methods)==9
    for method in methods:
        assert 'NotImplementedError: history summary is not implemented' in run(
            [sys.executable,'-B','-m','unittest','test_summary.Summary.'+method],project,False)
    (project/'history.py').write_text(head)
    premise={'kind':'Frozen-source independent single-absence premise proof','model_calls':0,
             'correct_reference':'passes 19 tests', 'python':sys.version.split()[0],'surviving_history_mutant':'absent snapshot independence',
             'independent_mutation_probe':'rejects shared absent dict','neighboring_history_mutants_rejected':len(history_variants)-1,
             'absence_null_controls':'history output and actual snapshot helper mutations both rejected by suite and independent probe',
             'new_summary_mutants_rejected':len(summary_variants),'new_test_methods_fail_on_base':len(methods)}
    (batch/'premise-audit.json').write_text(json.dumps(premise,indent=2)+'\n')
    print(json.dumps(premise,indent=2),flush=True)
