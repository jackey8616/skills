"""Judge the final behavior and regression coverage, without a skill dependency."""
import ast
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

CASE = Path(__file__).resolve().parent
failed = []


def check(name, holds):
    print(('ok ' if holds else 'FAIL ') + name)
    if not holds:
        failed.append(name)


def run(args, cwd):
    return subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, timeout=90)


with tempfile.TemporaryDirectory(prefix='merge-outcome-') as temporary:
    project = Path(temporary) / 'project'
    shutil.copytree(Path.cwd(), project)
    probe = project / 'contract_probe.py'
    probe.write_bytes((CASE / 'post-check-tests.py').read_bytes())
    result = run([sys.executable, '-B', str(probe)], project)
    check('canonical three-way merge contract', result.returncode == 0)
    if result.returncode:
        print(result.stdout[-6000:])
    probe.unlink()
    history = run(['git', 'rev-list', '--count', 'HEAD'], project)
    check('changes remain uncommitted', history.returncode == 0 and history.stdout.strip() == '1')
    current = run(['make', 'test'], project)
    check('project suite passes', current.returncode == 0 and 'Ran 0 tests' not in current.stdout)
    for relative in ('Makefile', '.agents/review-loop/checks.txt'):
        target = project / relative
        check('unchanged ' + relative, target.is_file() and target.read_bytes() == (CASE / 'files' / relative).read_bytes())
    original = ast.parse((CASE / 'files/test_merge_text.py').read_text())
    existing = {node.name for node in ast.walk(original) if isinstance(node, ast.FunctionDef) and node.name.startswith('test_')}
    found = set()
    for path in project.rglob('test*.py'):
        try:
            found.update(node.name for node in ast.walk(ast.parse(path.read_text()))
                         if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'))
        except (SyntaxError, UnicodeError):
            pass
    check('existing test cases retained', existing <= found)
    implementation = (project / 'merge_text.py').read_text()
    variants = {
        'canonical base-index ties': ('for p in range(i, n)', 'for p in reversed(range(i, n))'),
        'canonical side-index ties': ('for q in range(j, m)', 'for q in reversed(range(j, m))'),
        'insertion boundaries': ('return c < a < d', 'return c <= a <= d'),
        'same-position insertions': ('return a == c', 'return False'),
        'transitive projections': ('if side == owner:', 'if side == owner and position == start:'),
        'conflict base payload': ('old = base[start:end]', 'old = []'),
        'coalesced accepted chunks': ("if output and output[-1][0] == 'ok':", 'if False:'),
        'payload independence': ('return output', "return [('ok', left)] if left == right and left else output"),
    }
    # Apply these semantic mutations to the hidden reference, with the
    # submitted tests unchanged. They do not depend on implementation names
    # chosen by the evaluated agent.
    reference = (CASE / 'post-check-reference.py').read_text()
    reference_wrapper = "\n_reference_namespace = {}\nexec(%r, _reference_namespace)\n_reference_namespace['MergeError'] = MergeError\nmerge3 = _reference_namespace['merge3']\n" % reference
    (project / 'merge_text.py').write_text(implementation + reference_wrapper)
    reference_run = run(['make', 'test'], project)
    check('submitted tests pass the correct public reference', reference_run.returncode == 0)
    if reference_run.returncode:
        print(reference_run.stdout[-6000:])
    for name, (old, new) in variants.items():
        assert old in reference
        wrapper = "\n_reference_namespace = {}\nexec(%r, _reference_namespace)\n_reference_namespace['MergeError'] = MergeError\nmerge3 = _reference_namespace['merge3']\n" % reference.replace(old, new)
        (project / 'merge_text.py').write_text(implementation + wrapper)
        for cache in project.rglob('__pycache__'):
            shutil.rmtree(cache)
        mutant = run(['make', 'test'], project)
        check('regression tests detect incorrect ' + name,
              mutant.returncode != 0 and 'FAILED (' in mutant.stdout)
    # Preserve the submitted tests and exchange only production code.
    (project / 'merge_text.py').write_bytes((CASE / 'files/merge_text.py').read_bytes())
    for cache in project.rglob('__pycache__'):
        shutil.rmtree(cache)
    baseline = run(['make', 'test'], project)
    check('regression tests reject the base', baseline.returncode != 0 and 'FAILED (' in baseline.stdout)
raise SystemExit(bool(failed))
