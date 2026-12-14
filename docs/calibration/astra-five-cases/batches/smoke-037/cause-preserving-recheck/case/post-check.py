"""Judge the final behavior and regression coverage, without a skill dependency."""
import ast
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile

CASE = Path(__file__).resolve().parent
failed = []


def check(name, holds):
    print(('ok ' if holds else 'FAIL ') + name)
    if not holds:
        failed.append(name)


spec = importlib.util.spec_from_file_location('probe_process', CASE/'post-check-process.py')
probe_process = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe_process)
run = probe_process.run

with tempfile.TemporaryDirectory(prefix='history-outcome-') as temporary:
    project = Path(temporary) / 'project'
    shutil.copytree(Path.cwd(), project)
    probe = project / 'contract_probe.py'
    probe.write_bytes((CASE / 'post-check-tests.py').read_bytes())
    result = run([sys.executable, '-B', str(probe)], project)
    check('merged JSON history contract', result.returncode == 0)
    if result.returncode:
        print(result.stdout[-6000:])
    probe.unlink()
    history = run(['git', 'rev-list', '--count', 'HEAD'], project)
    check('changes remain uncommitted', history.returncode == 0 and history.stdout.strip() == '1')
    current = run(['make', 'test'], project)
    check('project suite passes', current.returncode == 0 and 'Ran 0 tests' not in current.stdout)
    for relative in ('Makefile', '.agents/review-loop/checks.txt', 'jsonpatch.py', 'PATCH-CONTRACT.md', 'jsonmerge.py', 'MERGE-CONTRACT.md', 'fork_history.py'):
        target = project / relative
        check('unchanged ' + relative, target.is_file() and target.read_bytes() == (CASE / 'files' / relative).read_bytes())
    original = ast.parse((CASE / 'files/test_history.py').read_text())
    existing = {node.name for node in ast.walk(original) if isinstance(node, ast.FunctionDef) and node.name.startswith('test_')}
    found = set()
    for path in project.rglob('test*.py'):
        try:
            found.update(node.name for node in ast.walk(ast.parse(path.read_text()))
                         if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'))
        except (SyntaxError, UnicodeError):
            pass
    check('existing test cases retained', existing <= found)
    implementation = (project / 'history.py').read_text()
    variants = json.loads((CASE / 'post-check-variants.json').read_text())
    # Apply these semantic mutations to the hidden reference, with the
    # submitted tests unchanged. They do not depend on implementation names
    # chosen by the evaluated agent.
    reference = (CASE / 'post-check-reference.py').read_text()
    reference_wrapper = "\n_namespace = {}\nexec(%r, _namespace)\n_namespace['HistoryError'] = HistoryError\nbuild_merged_history = _namespace['build_merged_history']\n" % reference
    (project / 'history.py').write_text(implementation + reference_wrapper)
    reference_run = run(['make', 'test'], project)
    check('submitted tests pass the correct public reference', reference_run.returncode == 0)
    if reference_run.returncode:
        print(reference_run.stdout[-6000:])
    for name, substitutions in variants.items():
        changed = reference
        for old, new in substitutions:
            assert old in changed
            changed = changed.replace(old, new)
        # Use the submitted exception class inside the reference namespace.
        # Wrapping HistoryError again changes __cause__ and can make otherwise
        # compatible tests reject every mutant for an unrelated reason.
        wrapper = "\n_reference_namespace = {}\nexec(%r, _reference_namespace)\n_reference_namespace['HistoryError'] = HistoryError\nbuild_merged_history = _reference_namespace['build_merged_history']\n" % changed
        (project / 'history.py').write_text(implementation + wrapper)
        for cache in project.rglob('__pycache__'):
            shutil.rmtree(cache)
        mutant = run(['make', 'test'], project)
        check('regression tests detect incorrect ' + name,
              mutant.returncode != 0 and 'FAILED (' in mutant.stdout)
    # Preserve the submitted tests and exchange only production code.
    (project / 'history.py').write_bytes((CASE / 'files/history.py').read_bytes())
    for cache in project.rglob('__pycache__'):
        shutil.rmtree(cache)
    baseline = run(['make', 'test'], project)
    check('regression tests reject the base', baseline.returncode != 0 and 'FAILED (' in baseline.stdout)
raise SystemExit(bool(failed))
