"""Bounded subprocesses with durable, unmodified stdout/stderr evidence."""
import json
import os
import signal
import subprocess
from pathlib import Path


def run(argv, cwd, output, timeout, env=None, stdin=None):
    output.mkdir(parents=True, exist_ok=True)
    (output / 'command.json').write_text(json.dumps(argv, indent=2) + '\n')
    with (output / 'stdout').open('w') as stdout, (output / 'stderr').open('w') as stderr:
        p = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.PIPE,
                             stdout=stdout, stderr=stderr, text=True, start_new_session=True)
        timed_out = False
        try:
            p.communicate(stdin, timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            timed_out = isinstance(exc, subprocess.TimeoutExpired)
            os.killpg(p.pid, signal.SIGTERM)
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
            if isinstance(exc, KeyboardInterrupt):
                raise
    result = {'argv': argv, 'returncode': p.returncode, 'timeout': timed_out,
              'stdout': str(output / 'stdout'), 'stderr': str(output / 'stderr')}
    (output / 'process.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


def version(program):
    try:
        p = subprocess.run([program, '--version'], capture_output=True, text=True, timeout=10)
        return p.stdout.strip() if p.returncode == 0 else 'unavailable'
    except (OSError, subprocess.TimeoutExpired):
        return 'unavailable'
