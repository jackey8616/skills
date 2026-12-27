"""Offline probe of codex-cli 0.177.1's app-server answer to turn/interrupt.

A local stand-in Responses endpoint answers each model request from a plan;
a driver speaks JSON-RPC to `codex app-server --stdio` and sends turn/interrupt
when a scenario's trigger is seen. No real model, no billed run. It writes the
reduced capture codex-app-interrupt.json (README.md beside it says what it
keeps); it is not a test and no test runs it.

    npm install @openai/codex@0.177.1
    python3 codex_interrupt_probe.py node_modules/.bin/codex codex-app-interrupt.json

The stand-in model's responses are `exec` code cells, so the run enables
Codex's code mode (`features.code_mode`, `features.code_mode_only`), which
the models the evaluator runs get from their catalog entry. CODEX_HOME is a
directory under $HOME: Codex refuses to set up its helpers under /tmp.
"""
import http.server
import json
import os
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

CODEX = sys.argv[1]
CAPTURE = Path(sys.argv[2])
NOISE = {'warning', 'configWarning', 'remoteControl/status/changed', 'item/agentMessage/delta',
         'thread/tokenUsage/updated', 'account/rateLimits/updated'}


class Model:
    def __init__(self, plan):
        self.plan = list(plan)
        self.requests = []
        self.lock = threading.Lock()
        self.release = threading.Event()


def sse(handler, events):
    handler.send_response(200)
    handler.send_header('Content-Type', 'text/event-stream')
    handler.end_headers()
    for event in events:
        handler.wfile.write(('event: %s\ndata: %s\n\n' % (event['type'], json.dumps(event))).encode())
        handler.wfile.flush()


def response_events(number, step):
    rid = 'resp_probe_%d' % number
    items = []
    if 'exec' in step:
        items.append({'type': 'custom_tool_call', 'id': 'ctc_%d' % number, 'status': 'completed',
                      'call_id': 'call_%d' % number, 'name': 'exec', 'input': step['exec']})
    if 'text' in step:
        items.append({'type': 'message', 'id': 'msg_%d' % number, 'role': 'assistant', 'status': 'completed',
                      'phase': 'final_answer',
                      'content': [{'type': 'output_text', 'text': step['text'], 'annotations': []}]})
    events = [{'type': 'response.created', 'response': {'id': rid}}]
    for i, item in enumerate(items):
        events.append({'type': 'response.output_item.added', 'output_index': i, 'item': item})
        events.append({'type': 'response.output_item.done', 'output_index': i, 'item': item})
    events.append({'type': 'response.completed', 'response': {'id': rid, 'usage': {
        'input_tokens': 10, 'input_tokens_details': {'cached_tokens': 0}, 'output_tokens': 5,
        'output_tokens_details': {'reasoning_tokens': 0}, 'total_tokens': 15}}})
    return events


def serve(model):
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            self.send_response(404); self.end_headers()

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
            if not self.path.endswith('/responses'):
                self.send_response(404); self.end_headers(); return
            with model.lock:
                number = len(model.requests) + 1
                model.requests.append({'path': self.path, 'at': time.monotonic(), 'bytes': len(body)})
                step = model.plan.pop(0) if model.plan else {'hang': True}
            if step.get('hang'):
                # A request in flight: hold it until released or the client goes.
                model.release.wait(30)
                try:
                    self.send_response(500); self.end_headers()
                except OSError:
                    pass
                return
            if step.get('delay'):
                time.sleep(step['delay'])
            try:
                sse(self, response_events(number, step))
            except OSError:
                pass

    class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
    httpd = Server(('127.0.0.1', 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def write_file(name, extra=''):
    return 'text(await tools.exec_command({cmd:%s}))\n' % json.dumps(extra + 'echo %s > %s' % (name, name))


SCENARIOS = {
    # Interrupt once the 2nd response's call has its output, while the 3rd
    # model request is in flight.
    'in-flight': {
        'plan': [{'exec': write_file('file1')}, {'exec': write_file('file2')}, {'hang': True}],
        'trigger': ('call_output', 2),
    },
    # Interrupt while an operation of the 3rd response's call runs.
    'operation-running': {
        'plan': [{'exec': write_file('file1')}, {'exec': write_file('file2')},
                 {'exec': write_file('file3', 'sleep 3; ')}, {'text': 'done'}],
        'trigger': ('operation_started', 3),
    },
    # Interrupt a turn that already completed.
    'after-completed': {
        'plan': [{'exec': write_file('file1')}, {'text': 'done'}],
        'trigger': ('turn_completed', None),
    },
    # The 1st response is a final answer, a Stop hook blocks it once, and the
    # interrupt goes at the hook's blocked completion.
    'stop-hook': {
        'plan': [{'text': 'first answer'}, {'hang': True}],
        'trigger': ('hook_blocked', None),
        'hook': True,
    },
    # The 1st response's cell yields while it runs; the stop is at its
    # output, and the cell starts another operation after it.
    'yielded': {
        'plan': [{'exec': '// @exec: {"yield_time_ms": 300}\nawait tools.exec_command({cmd:"sleep 1; echo y1 > y1", yield_time_ms: 5000});\nawait tools.exec_command({cmd:"echo y2 > y2"});\ntext("cell done")\n'},
                 {'hang': True}],
        'trigger': ('call_output', 1),
    },
    'yielded-no-interrupt': {
        'plan': [{'exec': '// @exec: {"yield_time_ms": 300}\nawait tools.exec_command({cmd:"sleep 1; echo y1 > y1", yield_time_ms: 5000});\nawait tools.exec_command({cmd:"echo y2 > y2"});\ntext("cell done")\n'},
                 {'delay': 3, 'text': 'done'}],
        'trigger': ('never', None),
    },
    # The 3rd response completes, a final answer, before the interrupt is sent.
    'next-completes': {
        'plan': [{'exec': write_file('file1')}, {'exec': write_file('file2')}, {'text': 'third answer'}],
        'trigger': ('response_completed', 3),
    },
}

HOOK = r'''import json, os, sys
data = json.load(sys.stdin)
marker = os.path.join(os.environ['CODEX_HOME'], 'hook-blocked-once')
if os.path.exists(marker):
    sys.exit(0)
open(marker, 'w').close()
print(json.dumps({'decision': 'block', 'reason': 'Continue: write file9.'}))
'''


def run(name, scenario):
    model = Model(scenario['plan'])
    httpd = serve(model)
    port = httpd.server_address[1]
    home = Path(tempfile.mkdtemp(prefix='probe-home-', dir=os.path.expanduser('~')))
    project = Path(tempfile.mkdtemp(prefix='probe-project-'))
    subprocess.run(['git', 'init', '-q', str(project)], check=True)
    (home / 'config.toml').write_text(
        'model_provider = "fake"\nmodel = "fake-model"\n'
        '[model_providers.fake]\nname = "fake"\nbase_url = "http://127.0.0.1:%d/v1"\n'
        'wire_api = "responses"\nenv_key = "FAKE_KEY"\nrequest_max_retries = 0\nstream_max_retries = 0\n' % port)
    if scenario.get('hook'):
        (home / 'stop.py').write_text(HOOK)
        (home / 'hooks.json').write_text(json.dumps({'hooks': {'Stop': [{'hooks': [
            {'type': 'command', 'command': 'python3 %s' % (home / 'stop.py')}]}]}}))
    env = {k: v for k, v in os.environ.items() if not k.startswith('CODEX_')}
    env.update(CODEX_HOME=str(home), FAKE_KEY='dummy')
    proc = subprocess.Popen([CODEX, 'app-server', '--stdio', '-c', 'features.executed_tool_call_metadata=true',
                             '-c', 'features.multi_agent=false', '-c', 'features.apps=false',
                             '-c', 'features.code_mode=true', '-c', 'features.code_mode_only=true'],
                            cwd=project, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, start_new_session=True)
    wire, cond = [], threading.Condition()
    started = time.monotonic()

    def send(message):
        with cond:
            wire.append({'direction': 'send', 'message': message, 't': round(time.monotonic() - started, 3)})
        proc.stdin.write(json.dumps(message) + '\n'); proc.stdin.flush()

    def reader():
        for line in proc.stdout:
            message = json.loads(line)
            with cond:
                wire.append({'direction': 'receive', 'message': message, 't': round(time.monotonic() - started, 3)})
                cond.notify_all()
    threading.Thread(target=reader, daemon=True).start()

    def wait_for(pred, timeout=20):
        deadline = time.monotonic() + timeout
        with cond:
            while True:
                for record in wire:
                    if record['direction'] == 'receive' and pred(record['message']):
                        return record['message']
                left = deadline - time.monotonic()
                if left <= 0:
                    return None
                cond.wait(left)

    send({'id': 1, 'method': 'initialize', 'params': {'clientInfo': {'name': 'probe', 'version': '1'},
                                                       'capabilities': {'experimentalApi': True}}})
    wait_for(lambda m: m.get('id') == 1)
    send({'method': 'initialized', 'params': {}})
    config = {'features.multi_agent': False, 'features.apps': False, 'web_search': 'disabled'}
    if scenario.get('hook'):
        config.update({'features.hooks': True, 'bypass_hook_trust': True})
    send({'id': 2, 'method': 'thread/start', 'params': {'cwd': str(project), 'approvalPolicy': 'never',
          'sandbox': 'danger-full-access', 'dynamicTools': [], 'config': config,
          'experimentalRawEvents': True}})
    thread = wait_for(lambda m: m.get('id') == 2)
    tid = thread['result']['thread']['id']
    send({'id': 3, 'method': 'turn/start', 'params': {'threadId': tid,
          'input': [{'type': 'text', 'text': 'probe', 'text_elements': []}]}})
    turn = wait_for(lambda m: m.get('id') == 3)
    turn_id = turn['result']['turn']['id']
    kind, number = scenario['trigger']

    def trigger(m):
        meth, p = m.get('method'), m.get('params', {})
        if kind == 'call_output' and meth == 'rawResponseItem/completed' \
                and p['item']['type'] == 'custom_tool_call_output' and p['item']['call_id'] == 'call_%d' % number:
            return True
        if kind == 'operation_started' and meth == 'item/started' and p['item']['type'] == 'commandExecution' \
                and 'file%d' % number in p['item'].get('command', ''):
            return True
        if kind == 'turn_completed' and meth == 'turn/completed':
            return True
        if kind == 'hook_blocked' and meth == 'hook/completed' and p['run'].get('status') == 'blocked':
            return True
        if kind == 'response_completed' and meth == 'rawResponse/completed' \
                and p.get('responseId') == 'resp_probe_%d' % number:
            return True
        return False
    seen = wait_for(trigger, 30 if kind != 'never' else 8)
    result = {'scenario': name, 'triggered': bool(seen)}
    if seen:
        send({'id': 4, 'method': 'turn/interrupt', 'params': {'threadId': tid, 'turnId': turn_id}})
    wait_for(lambda m: m.get('method') == 'turn/completed', 20)
    wait_for(lambda m: m.get('id') == 4, 10)
    time.sleep(4)  # anything Codex sends after the turn ends, and an operation finishing
    model.release.set()
    proc.terminate()
    try:
        proc.wait(5)
    except subprocess.TimeoutExpired:
        proc.kill()
    httpd.shutdown()
    files = sorted(str(p.relative_to(project)) for p in project.rglob('*') if p.is_file() and '.git' not in p.parts)
    result.update(plan=scenario['plan'], trigger=list(scenario['trigger']), stop_hook=bool(scenario.get('hook')),
                  model_requests=len(model.requests), files=files, wire=reduce(wire, project, home))
    print(name, 'triggered', bool(seen), 'requests', len(model.requests), 'files', files)
    return result


def reduce(wire, project, home):
    """The wire from turn/start on, without setup and streaming noise, the
    turn's opening context messages (Codex's instructions and the prompt),
    and the run's own directories renamed."""
    kept, opening = [], True
    for record in wire:
        message = record['message']
        method = message.get('method')
        if method in NOISE or (record['direction'] == 'send' and method in ('initialize', 'initialized', 'thread/start')):
            continue
        if 'id' in message and not method and message['id'] in (1, 2):
            continue
        if method == 'rawResponseItem/completed' and opening and message['params']['item']['type'] == 'message':
            continue
        if method == 'rawResponseItem/completed' and message['params']['item']['type'] != 'message':
            opening = False
        if method == 'item/started' and message['params']['item']['type'] == 'userMessage':
            continue
        if method == 'item/completed' and message['params']['item']['type'] == 'userMessage':
            opening = False
            continue
        text = json.dumps(record).replace(str(project), '/project').replace(str(home), '/codex-home')
        kept.append(json.loads(text))
    return kept


capture = {'cli': 'codex-cli 0.177.1', 'probe': 'codex_interrupt_probe.py', 'scenarios': {}}
for name, scenario in SCENARIOS.items():
    capture['scenarios'][name] = run(name, scenario)
CAPTURE.write_text(json.dumps(capture, indent=1, ensure_ascii=False) + '\n')
