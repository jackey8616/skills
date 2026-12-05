"""Bounded subprocesses with durable, unmodified stdout/stderr evidence."""
import json
import os
import signal
import subprocess
import threading
from pathlib import Path

# Children run in their own sessions, so a terminal's Ctrl-C reaches only this
# process. With cases running on worker threads, the main thread stops every
# live child group here, and no new child starts once it has.
_live = set()
_lock = threading.Lock()
_stopping = threading.Event()


def start(argv, **kwargs):
    """Popen in a new session, tracked so stop_all() can end it."""
    with _lock:
        if _stopping.is_set():
            raise KeyboardInterrupt
        p = subprocess.Popen(argv, start_new_session=True, **kwargs)
        _live.add(p)
    return p


def resume():
    """Allow children again, once every worker that stop_all() stopped has ended."""
    _stopping.clear()


def forget(p):
    with _lock:
        _live.discard(p)


def stop_all():
    """Refuse new children and SIGTERM every live child's process group."""
    with _lock:
        _stopping.set()
        live = list(_live)
    for p in live:
        try:
            os.killpg(p.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


def run(argv, cwd, output, timeout, env=None, stdin=None):
    output.mkdir(parents=True, exist_ok=True)
    (output / 'command.json').write_text(json.dumps(argv, indent=2) + '\n')
    with (output / 'stdout').open('w') as stdout, (output / 'stderr').open('w') as stderr:
        p = start(argv, cwd=cwd, env=env, stdin=subprocess.PIPE,
                  stdout=stdout, stderr=stderr, text=True)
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
        finally:
            forget(p)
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
