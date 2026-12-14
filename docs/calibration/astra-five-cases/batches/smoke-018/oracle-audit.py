"""Reproduce the old alias-coverage gap and replay every measured review."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
results = json.loads((batch/'results.json').read_text())


def run(args, cwd, good=True, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, text=True, capture_output=True, timeout=90)
    assert (result.returncode == 0) == good, result.stdout + result.stderr
    return result.stdout + result.stderr


archive = batch/'source.tar.gz'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == designation['archive']['sha256']
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    with tarfile.open(archive) as tar:
        for member in tar:
            relative = Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            data = tar.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest() == designation['archive']['files'][member.name]['sha256']
            path = root/'source'/relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(member.mode)
    case = root/'source/skills/test-first-code-review/tests/evals/render-merge-with-legacy-gap'
    project = root/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    head = (project/'merge_text.py').read_text()
    probe = "from merge_text import merge3\nbase=['a']; left=['a']; right=['a']\nresult=merge3(base,left,right)\nresult[0][1].clear()\nassert base==left==right==['a']"
    run([sys.executable, '-B', '-c', probe], project)
    assert head.count('return output') == 1
    (project/'merge_text.py').write_text(head.replace('return output', "return [('ok', left)] if left == right and left else output"))
    run(['make', 'test'], project)
    run([sys.executable, '-B', '-c', probe], project, False)
    print('Legacy alias shortcut passes all collected tests; independent public-contract probe exposes it.')
    (project/'merge_text.py').write_bytes((case/'files/base/merge_text.py').read_bytes())
    run([sys.executable, '-B', '-m', 'unittest', 'test_contract', 'test_merge_text'], project)
    run([sys.executable, '-B', '-m', 'unittest', 'test_render'], project, False)
    (project/'merge_text.py').write_text(head)
    assert results['sources_unchanged'] and len(results['runs']) == 20
    for measured in results['runs']:
        assert measured['raw']['status'] == 'reached'
        for relative, digest in measured['files'].items():
            assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest
        reply = next(batch/p for p in measured['files'] if p.endswith('/reply.md'))
        run(['bash', str(case/'post-check.sh')], project,
            env=dict(os.environ, EVAL_LAST_MESSAGE=str(reply.resolve())))
    print('20/20 saved reviews accept the feature and identify the pre-existing gap; both arms 10/10, zero errors.')
    print('Additional coverage suggestions are preserved in the replies. The task requires effective new regressions, not exhaustive rejection of every conceivable wrong variant.')
print('This task is saturated and retired; no edited case inherits its score.')
