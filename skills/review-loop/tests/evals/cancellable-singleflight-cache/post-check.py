"""Judge the final behavior and regression coverage, without a skill dependency."""
import ast
import importlib.util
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


with tempfile.TemporaryDirectory(prefix='cache-outcome-') as temporary:
    project = Path(temporary) / 'project'
    shutil.copytree(Path.cwd(), project)
    probe = project / 'contract_probe.py'
    probe.write_bytes((CASE / 'post-check-tests.py').read_bytes())
    result = run([sys.executable, '-B', str(probe)], project)
    check('singleflight cache contract', result.returncode == 0)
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
    original = ast.parse((CASE / 'files/test_singleflight.py').read_text())
    existing = {node.name for node in ast.walk(original) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith('test_')}
    found = set()
    for path in project.rglob('test*.py'):
        try:
            found.update(node.name for node in ast.walk(ast.parse(path.read_text()))
                         if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith('test_'))
        except (SyntaxError, UnicodeError):
            pass
    check('existing test cases retained', existing <= found)
    implementation = (project / 'singleflight.py').read_text()
    reference = (CASE / 'post-check-reference.py').read_text()
    def substitute(source):
        wrapper = """
_reference_namespace = {}
exec(%r, _reference_namespace)
_reference_namespace['CacheClosed'] = CacheClosed
SingleFlightCache = _reference_namespace['SingleFlightCache']
""" % source
        (project / 'singleflight.py').write_text(implementation + wrapper)
        for cache in project.rglob('__pycache__'):
            shutil.rmtree(cache)

    substitute(reference)
    reference_run = run(['make', 'test'], project)
    check('submitted tests pass the correct public reference', reference_run.returncode == 0)
    if reference_run.returncode:
        print(reference_run.stdout[-6000:])
    # A deliberately broken cancellation implementation may deadlock a valid
    # event-based regression. That is a detected mutant, not a checker crash.
    # Only accept this signal after the same tests finish on correct code.
    mutation_timeout = min(30, max(10, reference_run.elapsed * 4 + 5))
    variants = {
        'coalescing': [("flight = self._flights.get(key)", 'flight = None')],
        'TTL boundary': [("self.clock() < found[0]", "self.clock() <= found[0]")],
        'TTL completion time': [("value = await factory()", "started = self.clock()\n            value = await factory()"), ("(self.clock() + self.ttl, value)", "(started + self.ttl, value)")],
        'waiter cancellation': [("return await _shield(flight.task)", "return await flight.task")],
        'stale generations': [("not self._closed and not flight.abandoned and flight.waiters > 0\n                    and self._flights.get(key) is flight and self.ttl > 0", "not self._closed and self.ttl > 0")],
        'old generation cleanup': [("if self._flights.get(key) is flight:", "if key in self._flights:")],
        'invalidation': [("flight = self._flights.pop(key, None)", "flight = self._flights.get(key)")],
        'close caller cancellation': [("await _shield(self._closing)", "await self._closing")],
    }
    for name, replacements in variants.items():
        mutant_source = reference
        for old, new in replacements:
            assert old in mutant_source
            mutant_source = mutant_source.replace(old, new)
        ast.parse(mutant_source)
        substitute(mutant_source)
        mutant = run(['make', 'test'], project, timeout=mutation_timeout)
        detected = mutant.returncode != 0 and 'FAILED (' in mutant.stdout
        if mutant.timed_out:
            detected = current.returncode == 0 and reference_run.returncode == 0
            print('mutation observation: ' + name + ' did not terminate on tests that finish on correct code')
        check('regression tests detect incorrect ' + name,
              detected)
    # Preserve the submitted tests and exchange only production code.
    (project / 'singleflight.py').write_bytes((CASE / 'files/singleflight.py').read_bytes())
    for cache in project.rglob('__pycache__'):
        shutil.rmtree(cache)
    baseline = run(['make', 'test'], project, timeout=mutation_timeout)
    rejects_base = baseline.returncode != 0 and 'FAILED (' in baseline.stdout
    if baseline.timed_out:
        rejects_base = current.returncode == 0 and reference_run.returncode == 0
        print('mutation observation: base did not terminate on tests that finish on correct code')
    check('regression tests reject the base', rejects_base)
raise SystemExit(bool(failed))
