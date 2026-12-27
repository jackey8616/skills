"""Recorded Codex app-server transport for evaluation-owned dynamic tools.

The reader stays independent of tool handlers: an Agent handler can start a
fresh thread and wait for it while that child makes its own tool calls. Every
wire message is saved before dispatch. This module neither grades nor invents
Claude trace records.

Handlers must honor remaining() and clean up their own resources. Shutdown
cannot forcibly cancel Python handler code; process.json reports any handler
still running, which an evaluator must treat as incomplete execution.
"""
import concurrent.futures
import json
import os
import signal
import subprocess
import threading
import time

from .process import forget, start


class ProtocolError(RuntimeError):
    pass


class AppServer:
    def __init__(self, argv, cwd, output, env, timeout, handler):
        self.deadline = time.monotonic() + timeout
        self.handler = handler
        self.condition = threading.Condition(threading.RLock())
        self.write_lock = threading.Lock()
        self.pending = {}
        self.notifications = []
        self.requests = set()
        self.workers = []
        self.next_id = 0
        # Each turn's limit (turn_limit.TurnLimit), fed every message received,
        # and each turn/interrupt the evaluator sent: its request id, to the
        # thread and turn it stops.
        self.watchers = []
        self.interrupts = {}
        self.failure = None
        self.closing = False
        output.mkdir(parents=True, exist_ok=False)
        self.output = output
        (output / 'command.json').write_text(json.dumps(argv, indent=2) + '\n')
        self.wire = (output / 'wire.jsonl').open('w')
        self.stdout = (output / 'stdout').open('w')
        self.stderr = (output / 'stderr').open('w')
        try:
            self.process = start(argv, cwd=cwd, env=env, stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=self.stderr, text=True)
        except BaseException:
            self.wire.close()
            self.stdout.close()
            self.stderr.close()
            raise
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def remaining(self):
        seconds = self.deadline - time.monotonic()
        if seconds <= 0:
            failure = TimeoutError('Codex app-server evaluation deadline exceeded')
            self._fail(failure)
            raise failure
        return seconds

    def _record(self, direction, message):
        with self.condition:
            self.wire.write(json.dumps({'direction': direction, 'message': message}, ensure_ascii=False) + '\n')
            self.wire.flush()

    def _fail(self, exc):
        with self.condition:
            if self.failure is None:
                self.failure = exc
            for future in self.pending.values():
                if not future.done():
                    future.set_exception(self.failure)
            self.condition.notify_all()

    def _check(self):
        if self.failure:
            raise self.failure
        if self.closing:
            raise ProtocolError('Codex app-server is closed')
        self.remaining()

    def _send(self, message):
        with self.write_lock:
            with self.condition:
                self._check()
            self._record('send', message)
            try:
                self.process.stdin.write(json.dumps(message) + '\n')
                self.process.stdin.flush()
            except (BrokenPipeError, OSError) as exc:
                self._fail(ProtocolError('Codex app-server input closed'))
                raise self.failure from exc

    def _post(self, method, params, stops=None):
        """Send a request and return its id and its reply's future, unawaited.
        stops: for a turn/interrupt, the (thread, turn) it stops, kept before
        it is sent, so its reply is read knowing it."""
        with self.condition:
            self._check()
            self.next_id += 1
            request_id = self.next_id
            future = concurrent.futures.Future()
            self.pending[request_id] = future
            if stops:
                self.interrupts[request_id] = stops
        self._send({'id': request_id, 'method': method, 'params': params})
        return request_id, future

    def request(self, method, params):
        request_id = None
        try:
            request_id, future = self._post(method, params)
            try:
                return future.result(timeout=self.remaining())
            except concurrent.futures.TimeoutError as exc:
                failure = TimeoutError('Codex app-server request deadline exceeded: ' + method)
                self._fail(failure)
                raise failure from exc
        finally:
            with self.condition:
                self.pending.pop(request_id, None)

    def initialize(self):
        result = self.request('initialize', {
            'clientInfo': {'name': 'skills_eval', 'version': '1'},
            'capabilities': {'experimentalApi': True}})
        self._send({'method': 'initialized', 'params': {}})
        return result

    def start_thread(self, params):
        result = self.request('thread/start', {**params, 'experimentalRawEvents': True})
        if not isinstance(result.get('thread', {}).get('id'), str):
            failure = ProtocolError('thread/start returned no thread identity')
            self._fail(failure)
            raise failure
        return result

    def turn(self, thread_id, prompt, limit=None):
        """Run one turn of thread_id to its end, its turn/completed's turn.

        With a limit (turn_limit.TurnLimit), the limit watches every message
        received while the turn goes, and once it says the turn is due to stop,
        the turn is sent one turn/interrupt. A turn stopped that way may end
        `interrupted`; any other turn that doesn't end `completed`, with no
        error, fails the run, as before. A turn/interrupt that reaches a turn
        that had already completed gets an error reply, which doesn't fail the
        run either (_read)."""
        if limit is not None:
            with self.condition:
                self.watchers.append(limit)
        result = self.request('turn/start', {'threadId': thread_id,
            'input': [{'type': 'text', 'text': prompt, 'text_elements': []}]})
        turn_id = result.get('turn', {}).get('id')
        if not isinstance(turn_id, str):
            failure = ProtocolError('turn/start returned no turn identity')
            self._fail(failure)
            raise failure
        interrupt = None
        while True:
            with self.condition:
                self._check()
                if limit is None or interrupt is not None or not limit.due:
                    matching = [p for method, p in self.notifications if method == 'turn/completed'
                                and p.get('threadId') == thread_id and p.get('turn', {}).get('id') == turn_id]
                    if matching:
                        if len(matching) != 1:
                            failure = ProtocolError('Duplicate turn completion')
                            self._fail(failure)
                            raise failure
                        completed = matching[0]['turn']
                        stopped = interrupt is not None and completed.get('status') == 'interrupted'
                        if (completed.get('status') != 'completed' and not stopped) or completed.get('error'):
                            failure = ProtocolError('Codex turn did not complete successfully: ' + json.dumps(completed))
                            self._fail(failure)
                            raise failure
                        if interrupt is None:
                            return completed
                    else:
                        self.condition.wait(timeout=self.remaining())
                        continue
            if interrupt is None:
                # Sent outside the condition: _send takes the write lock first.
                _, interrupt = self._post('turn/interrupt', {'threadId': thread_id, 'turnId': turn_id},
                                          (thread_id, turn_id))
                continue
            # The interrupt's own reply, before the turn is handed back.
            try:
                interrupt.result(timeout=self.remaining())
            except concurrent.futures.TimeoutError as exc:
                failure = TimeoutError('Codex app-server request deadline exceeded: turn/interrupt')
                self._fail(failure)
                raise failure from exc
            return completed

    def _tool(self, message):
        try:
            with self.condition:
                self._check()
            result = self.handler(message['params'])
            if (not isinstance(result, dict) or type(result.get('success')) is not bool
                    or not isinstance(result.get('contentItems'), list)
                    or any(not isinstance(item, dict) or item.get('type') != 'inputText'
                           or not isinstance(item.get('text'), str) for item in result['contentItems'])):
                raise ProtocolError('Dynamic tool handler returned an invalid result')
            self._send({'id': message['id'], 'result': result})
        except BaseException as exc:
            # Infrastructure exceptions invalidate the run. They never become a
            # successful tool output or a behavioural failure.
            self._fail(exc)

    def _read(self):
        try:
            for line in self.process.stdout:
                self.stdout.write(line)
                self.stdout.flush()
                message = json.loads(line)
                if not isinstance(message, dict):
                    raise ProtocolError('App-server message is not an object')
                self._record('receive', message)
                with self.condition:
                    if self.closing:
                        return
                    if 'method' in message and 'id' in message:
                        if message['method'] != 'item/tool/call':
                            raise ProtocolError('Unexpected server request: ' + message['method'])
                        if message['id'] in self.requests:
                            raise ProtocolError('Duplicate server request ID')
                        self.requests.add(message['id'])
                        self.workers = [w for w in self.workers if w.is_alive()]
                        if len(self.workers) >= 64:
                            raise ProtocolError('Too many simultaneous dynamic tool calls')
                        worker = threading.Thread(target=self._tool, args=(message,), daemon=True)
                        self.workers.append(worker)
                        worker.start()
                    elif 'id' in message:
                        future = self.pending.get(message['id'])
                        if future is None or future.done():
                            raise ProtocolError('Unmatched or repeated app-server response')
                        if 'error' in message and self._finished(message['id']):
                            # A turn/interrupt that reached a turn already completed.
                            future.set_result({'error': message['error']})
                        elif 'error' in message:
                            self._fail(ProtocolError(json.dumps(message['error'])))
                        elif 'result' in message:
                            future.set_result(message['result'])
                        else:
                            raise ProtocolError('App-server response has no result or error')
                    elif 'method' in message:
                        self.notifications.append((message['method'], message.get('params', {})))
                    else:
                        raise ProtocolError('Unrecognized app-server message')
                    for watcher in self.watchers:
                        watcher.observe(message)
                    self.condition.notify_all()
            if not self.closing:
                raise ProtocolError('Codex app-server exited before transport shutdown')
        except BaseException as exc:
            if not self.closing:
                self._fail(exc)

    def _finished(self, request_id):
        """Whether request_id is a turn/interrupt whose turn had completed."""
        stopped = self.interrupts.get(request_id)
        return stopped is not None and any(
            method == 'turn/completed' and p.get('threadId') == stopped[0]
            and p.get('turn', {}).get('id') == stopped[1] for method, p in self.notifications)

    def close(self):
        with self.condition:
            if self.closing:
                return
            failure = self.failure
            self.closing = True
            self._fail(ProtocolError('Codex app-server is closed'))
        if self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait()
        self.reader.join(timeout=5)
        stop_wait = time.monotonic() + 2
        for worker in self.workers:
            worker.join(timeout=max(0, stop_wait - time.monotonic()))
        forget(self.process)
        self.process.stdin.close()
        self.process.stdout.close()
        self.wire.close()
        self.stdout.close()
        self.stderr.close()
        (self.output / 'process.json').write_text(json.dumps({
            'returncode': self.process.returncode, 'shutdown_requested': True,
            'failure': str(failure) if failure else None,
            'handlers_still_running': sum(w.is_alive() for w in self.workers)}, indent=2) + '\n')

    def __enter__(self):
        return self

    def __exit__(self, _kind, exc, _traceback):
        if exc is not None:
            self._fail(exc)
        self.close()
