"""Offline wire-level transport checks; the fake server is not grading evidence."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from eval_runner.app_server import AppServer, ProtocolError


FAKE = r'''
import json, sys
mode = sys.argv[1]
threads = 0
def emit(v):
    print(json.dumps(v), flush=True)
for line in sys.stdin:
    request = json.loads(line)
    method = request.get('method')
    if method == 'initialized':
        continue
    if method == 'initialize':
        if mode == 'eof':
            sys.exit(0)
        if mode == 'malformed':
            print('not json', flush=True)
            continue
        if mode == 'unmatched':
            emit({'id': 99999, 'result': {}})
            continue
        if mode == 'timeout':
            continue
        if mode == 'error':
            emit({'id': request['id'], 'error': {'message': 'unsupported protocol'}})
            continue
        emit({'id': request['id'], 'result': {'userAgent': 'fake server'}})
    elif method == 'thread/start':
        threads += 1
        emit({'id': request['id'], 'result': {'thread': {'id': str(threads)}, 'model': 'fake'}})
    elif method == 'turn/start':
        tid = request['params']['threadId']
        turn = {'id': 'turn-' + tid, 'status': 'completed', 'error': None}
        emit({'id': request['id'], 'result': {'turn': turn}})
        if mode == 'failed-root':
            turn['status'] = 'failed'
            turn['error'] = {'message': 'root execution failed'}
            emit({'method': 'turn/completed', 'params': {'threadId': tid, 'turn': turn}})
            continue
        if tid == '1':
            call = {'id': 0, 'method': 'item/tool/call', 'params': {
                'threadId': tid, 'turnId': turn['id'], 'callId': 'native-call',
                'tool': 'Agent', 'arguments': {'prompt': 'Exact child prompt'}}}
            if mode == 'approval':
                call['method'] = 'item/commandExecution/requestApproval'
            emit(call)
        else:
            emit({'method': 'turn/completed', 'params': {'threadId': 'unrelated', 'turn': turn}})
            if mode == 'failed':
                turn['status'] = 'failed'
                turn['error'] = {'message': 'execution failed'}
            emit({'method': 'turn/completed', 'params': {'threadId': tid, 'turn': turn}})
    elif method is None and request.get('id') == 0:
        emit({'method': 'turn/completed', 'params': {'threadId': '1',
            'turn': {'id': 'turn-1', 'status': 'completed', 'error': None}}})
'''


class AppServerTests(unittest.TestCase):
    def server(self, root, mode='normal', handler=None, timeout=5):
        return AppServer([sys.executable, '-u', '-c', FAKE, mode], root,
                         root / 'transport', dict(os.environ), timeout, handler)

    def test_nested_tool_can_wait_for_fresh_child_without_blocking_reader(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            calls = []
            def handler(params):
                calls.append(params)
                child = server.start_thread({'dynamicTools': []})['thread']['id']
                self.assertEqual(child, '2')
                server.turn(child, params['arguments']['prompt'])
                return {'success': True, 'contentItems': [{'type': 'inputText', 'text': 'Child answer'}]}
            with self.server(root, handler=handler) as server:
                server.initialize()
                tid = server.start_thread({})['thread']['id']
                self.assertEqual(server.turn(tid, 'Parent prompt')['status'], 'completed')
            self.assertIsNotNone(server.process.poll())
            wire = [json.loads(l) for l in (root / 'transport/wire.jsonl').read_text().splitlines()]
            sent = [r['message'] for r in wire if r['direction'] == 'send']
            turns = [m['params'] for m in sent if m.get('method') == 'turn/start']
            self.assertEqual([p['input'][0]['text'] for p in turns], ['Parent prompt', 'Exact child prompt'])
            self.assertEqual(calls[0]['callId'], 'native-call')
            self.assertEqual(next(m for m in sent if m.get('id') == 0)['result']['contentItems'][0]['text'], 'Child answer')

    def test_failed_child_and_handler_errors_invalidate_parent(self):
        for mode in ('failed', 'handler-error', 'invalid-result', 'invalid-content'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
                def handler(params):
                    if mode == 'handler-error':
                        raise OSError('evidence storage failed')
                    if mode == 'invalid-result':
                        return {'success': True}
                    if mode == 'invalid-content':
                        return {'success': True, 'contentItems': [None]}
                    child = server.start_thread({})['thread']['id']
                    server.turn(child, 'child')
                with self.server(Path(temp), mode=mode, handler=handler) as server:
                    server.initialize()
                    tid = server.start_thread({})['thread']['id']
                    with self.assertRaises((ProtocolError, OSError)):
                        server.turn(tid, 'parent')

    def test_protocol_failures_are_not_successful_empty_responses(self):
        for mode in ('eof', 'malformed', 'unmatched', 'error'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
                with self.server(Path(temp), mode=mode) as server:
                    with self.assertRaises((ProtocolError, ValueError)):
                        server.initialize()
                if mode == 'malformed':
                    self.assertEqual((Path(temp) / 'transport/stdout').read_text(), 'not json\n')
                self.assertIsNotNone(json.loads((Path(temp) / 'transport/process.json').read_text())['failure'])

    def test_unexpected_approval_request_is_not_approved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.server(root, mode='approval') as server:
                server.initialize()
                tid = server.start_thread({})['thread']['id']
                with self.assertRaisesRegex(ProtocolError, 'Unexpected server request'):
                    server.turn(tid, 'parent')
            wire = [json.loads(l) for l in (root / 'transport/wire.jsonl').read_text().splitlines()]
            self.assertFalse(any(r['direction'] == 'send' and r['message'].get('id') == 0 for r in wire))

    def test_request_deadline_closes_process_and_retains_wire(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.server(root, mode='timeout', timeout=0.2) as server:
                with self.assertRaises(TimeoutError):
                    server.initialize()
            self.assertIsNotNone(server.process.poll())
            self.assertIn('initialize', (root / 'transport/wire.jsonl').read_text())
            server.close()  # idempotent; no new process or log changes

    def test_failed_root_turn_is_recorded_even_when_caller_catches_it(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.server(root, mode='failed-root') as server:
                server.initialize()
                tid = server.start_thread({})['thread']['id']
                with self.assertRaisesRegex(ProtocolError, 'root execution failed'):
                    server.turn(tid, 'root')
            record = json.loads((root / 'transport/process.json').read_text())
            self.assertIn('root execution failed', record['failure'])


if __name__ == '__main__':
    unittest.main()
