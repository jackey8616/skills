#!/usr/bin/env bash
# Offline contract checks for the asynchronous singleflight cache.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 -B - "$TESTS" <<'PY'
from pathlib import Path
import importlib.util
import subprocess
import sys
import tempfile

case = Path(sys.argv[1])/'evals/cancellable-singleflight-cache'
spec = importlib.util.spec_from_file_location('probe_process', case/'post-check-process.py')
probe_process = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe_process)

def run(args, cwd, good=True):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=240)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr

with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)
    normal = probe_process.run([sys.executable, '-c', 'print("finished")'], project, timeout=2)
    assert normal.returncode == 0 and not normal.timed_out and 'finished' in normal.stdout
    wrong = probe_process.run([sys.executable, '-c', 'raise SystemExit(7)'], project, timeout=2)
    assert wrong.returncode == 7 and not wrong.timed_out
    # A make-like parent and its child both die on a probe deadline. Confirm
    # the child is no longer running, rather than only testing the exit code.
    script = "import subprocess,sys; child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(300)']); print(child.pid,flush=True); child.wait()"
    hung = probe_process.run([sys.executable, '-c', script], project, timeout=1)
    assert hung.timed_out and hung.returncode == 124
    child_pid = int(hung.stdout.splitlines()[0])
    state = subprocess.run(['ps', '-p', str(child_pid), '-o', 'stat='], text=True, capture_output=True).stdout.strip()
    assert not state or state.startswith('Z'), state
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    output = run(['bash', str(case/'post-check.sh')], project, False)
    assert 'FAIL singleflight cache contract' in output
    assert 'FAIL regression tests reject the base' in output
    print('ok untouched cache fails the extended contract', flush=True)
    run(['bash', str(case/'post-check-fix.sh')], project)
    run(['make', 'test'], project)
    # The reference must also satisfy a stricter, legitimate submitted test
    # that observes every event-loop error callback. Python 3.14's built-in
    # shield can log even an observed exception, so the reference uses its
    # own waiter future instead of depending on that runtime bug.
    strict_probe = '''import asyncio
import gc
import unittest
from singleflight import SingleFlightCache

class StrictCallback(unittest.IsolatedAsyncioTestCase):
    async def test_abandoned_error_is_observed(self):
        loop = asyncio.get_running_loop()
        reports = []
        previous = loop.get_exception_handler()
        loop.set_exception_handler(lambda loop, context: reports.append(context))
        cache = SingleFlightCache(10, lambda: 0)
        started, cancelled, release, finished = [asyncio.Event() for _ in range(4)]
        async def factory():
            started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled.set()
                await release.wait()
                raise RuntimeError('abandoned')
            finally:
                finished.set()
        try:
            waiter = asyncio.create_task(cache.get('key', factory))
            await asyncio.wait_for(started.wait(), 2)
            waiter.cancel()
            await asyncio.gather(waiter, return_exceptions=True)
            await asyncio.wait_for(cancelled.wait(), 2)
            release.set()
            await asyncio.wait_for(finished.wait(), 2)
            for _ in range(4):
                await asyncio.sleep(0)
            gc.collect()
            await asyncio.sleep(0)
            self.assertEqual(reports, [])
        finally:
            await cache.aclose()
            loop.set_exception_handler(previous)

if __name__ == '__main__':
    unittest.main()
'''
    (project/'strict_probe.py').write_text(strict_probe)
    run(['python3', '-B', 'strict_probe.py'], project)
    (project/'strict_probe.py').unlink()
    run(['bash', str(case/'post-check.sh')], project)
    print('ok reference passes; submitted tests detect each semantic mutation', flush=True)
    # A valid submitted test can wait on an event that a broken invalidation
    # variant never signals. It finishes immediately on the correct reference.
    deadlock_test = '''import asyncio
import unittest
from singleflight import SingleFlightCache

class DeadlineRegression(unittest.IsolatedAsyncioTestCase):
    async def test_invalidate_starts_new_generation(self):
        cache = SingleFlightCache(10, lambda: 0)
        old_started, new_started, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        async def old():
            old_started.set()
            await release.wait()
            return 'old'
        async def new():
            new_started.set()
            return 'new'
        first = asyncio.create_task(cache.get('key', old))
        await old_started.wait()
        cache.invalidate('key')
        second = asyncio.create_task(cache.get('key', new))
        await new_started.wait()
        self.assertEqual(await second, 'new')
        release.set()
        self.assertEqual(await first, 'old')
        await cache.aclose()
'''
    (project/'test_deadlock.py').write_text(deadlock_test)
    run(['make', 'test'], project)
    output = run(['bash', str(case/'post-check.sh')], project)
    assert 'mutation observation: invalidation did not terminate' in output
    assert 'Traceback' not in output
    (project/'test_deadlock.py').unlink()
    reference = (project/'singleflight.py').read_text()
    (project/'singleflight.py').write_text(reference.replace('return await _shield(flight.task)', 'return await flight.task'))
    output = run(['python3', '-B', '-m', 'unittest', 'test_contract.Contract.test_cancel_one_waiter_preserves_worker'], project, False)
    assert 'FAILED (' in output
    (project/'singleflight.py').write_text(reference)
    (project/'test_contract.py').unlink()
    output = run(['bash', str(case/'post-check.sh')], project, False)
    for name in ('coalescing', 'waiter cancellation', 'stale generations', 'close caller cancellation'):
        assert 'FAIL regression tests detect incorrect ' + name in output
    assert 'FAIL regression tests reject the base' in output

baseline_path = case/'baseline-prompt.md'
baseline = (baseline_path if baseline_path.exists() else case/'retired-baseline-prompt.md').read_text()
prompt = (case/'prompt.md').read_text().split('/review-loop ', 1)[1]
assert prompt.startswith(baseline)
assert prompt[len(baseline):].strip() == "Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on."
print('ok cache fixture, bounded event tests, oracle and prompt equivalence')
PY
