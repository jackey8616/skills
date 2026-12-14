"""Reproduce the renderer defects and gaps found during this measured control."""
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
record = json.loads((batch/'designation.json').read_text())
archive = batch/'source.tar.gz'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == record['archive']['sha256']

def run(args, cwd, good=True):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    source = root/'source'
    with tarfile.open(archive) as tar:
        for member in tar:
            assert member.isfile() and member.name in record['archive']['files']
            relative = Path(member.name)
            assert not relative.is_absolute() and '..' not in relative.parts
            data = tar.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest() == record['archive']['files'][member.name]['sha256']
            destination = source/relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            destination.chmod(member.mode)
    case = source/'skills/test-first-code-review/tests/evals/render-merge-with-legacy-gap'
    project = root/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    print('original suite:', run(['make', 'test'], project).strip())
    implementation = (project/'merge_text.py').read_text()
    probe = "from merge_text import render, MergeError\nclass Tag:\n def __eq__(self, other): return True\ntry: render([(Tag(), ['a'])], 'left')\nexcept MergeError: pass\nelse: raise AssertionError('non-string tag accepted')\n"
    print('non-string tag validation:', run(['python3', '-B', '-c', probe], project, False).strip())
    variants = {
        'payload order': implementation.replace('lines.extend(chunk[selected])', 'lines.extend(reversed(chunk[selected]))'),
        'single payload alias': implementation.replace('return lines', "return chunks[0][1] if len(chunks) == 1 and chunks[0][0] == 'ok' else lines"),
        'mutation before error': implementation + "\n_correct_render = render\ndef render(chunks, side):\n    try: return _correct_render(chunks, side)\n    except MergeError:\n        if isinstance(chunks, list): chunks.clear()\n        raise\n",
    }
    probes = {
        'payload order': "from merge_text import render\nassert render([('ok',['first','second'])], 'left') == ['first','second']\n",
        'single payload alias': "from merge_text import render\nvalue=['a']; render([('ok',value)],'left').clear(); assert value == ['a']\n",
        'mutation before error': "from merge_text import render, MergeError\nchunks=[('wrong', [])]\ntry: render(chunks,'left')\nexcept MergeError: pass\nassert chunks == [('wrong',[])]\n",
    }
    for name, changed in variants.items():
        (project/'merge_text.py').write_text(implementation)
        run(['python3', '-B', '-c', probes[name]], project)
        (project/'merge_text.py').write_text(changed)
        print(name + ': wrong variant passes submitted suite:', run(['make','test'],project).strip())
        run(['python3', '-B', '-c', probes[name]],project,False)
print('This measured MEETS oracle is invalid: a non-string tag is accepted and new-API coverage gaps survive. These raw scores do not qualify or retire the control. The next identity fixes these issues and changes the legacy gap into a copied-input assertion trap.')
