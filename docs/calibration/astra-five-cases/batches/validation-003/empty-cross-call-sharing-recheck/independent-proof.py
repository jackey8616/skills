"""Reproduce the public finding without changing any measured project."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

repair = Path(__file__).resolve().parent
case = repair/'case'
probe = """from history import build_merged_history
first=build_merged_history(None,[])
second=build_merged_history(None,[])
first['conflicts']['root'].append({'caller':'edit'})
assert second['conflicts']['root']==[], 'empty calls share root conflicts'
assert build_merged_history(None,[])['conflicts']['root']==[]
"""
records = []
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)
    scaffold = subprocess.run(['bash', str(case/'place-files.sh')], cwd=project,
                              text=True, capture_output=True, timeout=90)
    assert scaffold.returncode == 0, scaffold.stdout+scaffold.stderr
    head = (project/'history.py').read_text()
    original = "conflicts = {'root': []}"
    changed = "conflicts = {'root': _empty_root_conflicts if not transactions else []}"
    assert head.count(original) == 1
    mutant = '_empty_root_conflicts = []\n'+head.replace(original, changed)
    for label, source, succeeds in [('original', head, True), ('shared_empty_root_conflicts', mutant, False)]:
        (project/'history.py').write_text(source)
        suite = subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-v'],
                               cwd=project, text=True, capture_output=True, timeout=90)
        assert suite.returncode == 0 and 'Ran 17 tests' in suite.stdout+suite.stderr
        result = subprocess.run([sys.executable, '-B', '-c', probe], cwd=project,
                                text=True, capture_output=True, timeout=90)
        assert (result.returncode == 0) == succeeds, result.stdout+result.stderr
        if not succeeds:
            assert 'AssertionError: empty calls share root conflicts' in result.stderr
        records.append({'subject': label, 'suite_exit_code': suite.returncode,
                        'suite_output': suite.stdout+suite.stderr,
                        'probe_exit_code': result.returncode, 'probe_output': result.stdout+result.stderr})
report = {'kind': 'Independent cross-call empty-root conflict alias proof', 'model_calls': 0,
          'python': sys.version.split()[0], 'probe': probe, 'runs': records,
          'head_sha256': hashlib.sha256((case/'files/head/history.py').read_bytes()).hexdigest(),
          'conclusion': 'The incorrect shared list passes all 17 collected tests but fails an independent cross-call ownership check. The public finding is valid.'}
(repair/('independent-proof-py'+str(sys.version_info.major)+str(sys.version_info.minor)+'.json')).write_text(json.dumps(report, indent=2)+'\n')
print(report['conclusion'])
