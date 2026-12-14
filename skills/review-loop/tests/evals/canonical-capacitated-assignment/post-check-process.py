"""Bound a probe's whole process group, including a make-launched interpreter."""
import os
import signal
import subprocess
import time


def run(args, cwd, timeout=90):
    started = time.monotonic()
    process = subprocess.Popen(args, cwd=cwd, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True,
                               start_new_session=True)
    timed_out = False
    try:
        output, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        # Killing make alone leaves its Python test process running. Only this
        # freshly created group is ours; never signal other evaluator runs.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        output, _ = process.communicate()
    result = subprocess.CompletedProcess(args, 124 if timed_out else process.returncode, output)
    result.timed_out = timed_out
    result.elapsed = time.monotonic() - started
    if timed_out:
        result.stdout += f'\nProbe process group exceeded {timeout:g} seconds and was stopped.\n'
    return result
