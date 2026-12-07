"""A Codex follow rate's own judge: three votes, each a fresh Codex app-server
thread on the pinned judge model, with no tools. Offline: a stand-in app-server."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eval_runner import codex_app, runner
from eval_runner.follow import FollowRate
from eval_runner.app_server import ProtocolError
from eval_runner.core import discover
from eval_runner.judge import CodexJudge, grade, profile
from eval_runner.pins import BACKEND_VERSIONS, CODEX_JUDGE_EFFORT, CODEX_JUDGE_MODEL

REPO = Path(__file__).resolve().parents[2]
CASE = 'skills/deepen/tests/evals/empty-arguments-asks'


class JudgeServer:
    """Answers each turn with the next reply; records each server it stands in for."""
    servers = []
    replies = []
    model = CODEX_JUDGE_MODEL
    tool = None
    fail = None

    def __init__(self, argv, cwd, output, env, timeout, handler):
        import threading
        self.argv, self.cwd, self.env, self.params = argv, Path(cwd), env, None
        self.condition = threading.Condition()
        self.notifications = []
        self.home = Path(env['CODEX_HOME'])
        self.auth = (self.home / 'auth.json').read_text() if (self.home / 'auth.json').exists() else None
        JudgeServer.servers.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def initialize(self):
        pass

    def start_thread(self, params):
        self.params = params
        return {'thread': {'id': 't'}, 'model': JudgeServer.model}

    def turn(self, thread, text):
        if JudgeServer.fail:
            raise JudgeServer.fail
        self.prompt = text
        items = [{'type': 'userMessage'}, {'type': 'reasoning'}]
        if JudgeServer.tool:
            items.append({'type': JudgeServer.tool})
        items.append({'type': 'agentMessage', 'phase': 'final_answer', 'text': JudgeServer.replies.pop(0)})
        self.notifications = [('item/completed', {'threadId': thread, 'turnId': 'u', 'item': i}) for i in items]
        return {'id': 'u', 'status': 'completed'}


class CodexJudgeTests(unittest.TestCase):
    def setUp(self):
        JudgeServer.servers, JudgeServer.model, JudgeServer.tool, JudgeServer.fail = [], CODEX_JUDGE_MODEL, None, None
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name, 'codex-home')
        self.home.mkdir()
        (self.home / 'auth.json').write_text('{"token": "stand-in"}')
        for p in (patch('eval_runner.app_server.AppServer', JudgeServer),
                  patch('eval_runner.judge.version', return_value=BACKEND_VERSIONS['codex']),
                  patch.dict('os.environ', {'CODEX_HOME': str(self.home), 'CODEX_SANDBOX': 'x'})):
            p.start()
            self.addCleanup(p.stop)

    def judge(self, *replies):
        JudgeServer.replies = list(replies)
        return grade('The reply asks a question.', 'last_message', 'Which file?',
                     CodexJudge(Path(self.temp.name, 'judges', 'g')))

    def test_three_fresh_threads_on_the_pinned_model_majority_rules(self):
        result = self.judge('PASS', 'FAIL', 'PASS')
        self.assertTrue(result['passed'])
        self.assertEqual(result['votes'], [True, False, True])
        self.assertEqual(len(JudgeServer.servers), 3)
        self.assertEqual(len({s.home for s in JudgeServer.servers}), 3)
        for server in JudgeServer.servers:
            self.assertEqual(server.argv[:3], ['codex', 'app-server', '--stdio'])
            self.assertEqual(server.params['model'], CODEX_JUDGE_MODEL)
            self.assertEqual(server.params['config']['model_reasoning_effort'], CODEX_JUDGE_EFFORT)
            self.assertEqual((server.params['sandbox'], server.params['approvalPolicy'], server.params['dynamicTools']),
                             ('read-only', 'never', []))
            self.assertEqual(list(server.cwd.iterdir()), [])
            self.assertEqual(server.auth, '{"token": "stand-in"}')
            self.assertNotEqual(server.home, self.home)
            self.assertNotIn('CODEX_SANDBOX', server.env)
            self.assertIn('Which file?', server.prompt)
        self.assertEqual(result['judge']['transport'], 'codex')
        self.assertEqual(result['judge']['model'], CODEX_JUDGE_MODEL)
        self.assertFalse(self.judge('FAIL', 'PASS', 'FAIL')['passed'])

    def test_the_judge_never_leaves_the_auth_copy_behind(self):
        self.judge('PASS', 'PASS', 'PASS')
        for server in JudgeServer.servers:
            self.assertFalse(server.home.exists())
        self.assertFalse(list(Path(self.temp.name, 'judges').rglob('auth.json')))

    def test_another_model_a_tool_call_or_a_failed_turn_is_unavailable(self):
        for setup, why in ((lambda: setattr(JudgeServer, 'model', 'gpt-other'), 'model changed'),
                           (lambda: setattr(JudgeServer, 'tool', 'commandExecution'), 'used a tool'),
                           (lambda: setattr(JudgeServer, 'fail', ProtocolError('turn failed')), 'failed')):
            self.setUp()
            setup()
            result = self.judge('PASS', 'PASS', 'PASS')
            self.assertIsNone(result['passed'])
            self.assertIn(why, result['unavailable'])

    def test_another_codex_version_is_refused_before_any_vote(self):
        with patch('eval_runner.judge.version', return_value='codex-cli 0.1.0'):
            result = self.judge('PASS', 'PASS', 'PASS')
        self.assertIsNone(result['passed'])
        self.assertIn(BACKEND_VERSIONS['codex'], result['unavailable'])
        self.assertEqual(JudgeServer.servers, [])

    def test_native_only(self):
        self.assertEqual(profile('codex')['votes'], 3)
        with self.assertRaises(ValueError):
            profile('api')


class CodexTransportTests(unittest.TestCase):
    def test_the_codex_adapter_takes_only_the_codex_judge(self):
        case = discover(REPO, CASE)[0]
        judges = []

        def grade_with(g, evidence, project, transport=None):
            judges.append(transport)
            return {**g, 'status': 'evaluated', 'passed': True}

        class Server:
            def __init__(self, argv, cwd, transport, env, timeout, handler):
                self.transport = Path(transport)

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.transport.mkdir(parents=True, exist_ok=True)
                for name, text in (('process.json', '{}'), ('wire.jsonl', ''), ('stdout', '')):
                    (self.transport / name).write_text(text)
                return False

            def initialize(self):
                pass

            def start_thread(self, params):
                return {'thread': {'id': 'root'}, 'model': 'gpt-test'}

            def turn(self, thread, prompt):
                return {'id': 'turn'}

        evidence = {'complete': True, 'limitations': [], 'model_calls': 1, 'root_model_calls': 1, 'last_message': 'x'}
        with tempfile.TemporaryDirectory() as temp, patch('eval_runner.codex_app.AppServer', Server), \
                patch('eval_runner.codex_app.transform', lambda *a, **k: dict(evidence)), \
                patch('eval_runner.codex_app.grade', side_effect=grade_with):
            result = codex_app.execute(case, REPO, Path(temp), 1, None)
        self.assertEqual(result['runs'][0]['status'], 'passed')
        self.assertEqual(len(judges), len(case['graders']))
        self.assertTrue(all(isinstance(j, CodexJudge) for j in judges))
        self.assertEqual({j.profile['model'] for j in judges}, {CODEX_JUDGE_MODEL})
        self.assertEqual((result['judge']['transport'], result['judge']['model']), ('codex', CODEX_JUDGE_MODEL))

    def test_report_names_the_codex_judge(self):
        def execute(case, repo, dest, runs, model, **kwargs):
            self.assertEqual(kwargs, {})
            return {'runs': [{'status': 'unable', 'score': None, 'judgments': []}] * runs, 'execution_model': [None] * runs}
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {'TMPDIR': temp}), patch('eval_runner.runner.version', return_value=BACKEND_VERSIONS['codex']), \
                    patch('eval_runner.codex_app.execute', side_effect=execute):
                runner.main(FollowRate(), ['skills/deepen', '--vendor', 'codex', '--output', 'run'])
            report = json.loads(Path(temp, 'run/report.json').read_text())
        self.assertEqual(report['judge'], {'transport': 'codex', 'model': CODEX_JUDGE_MODEL})


if __name__ == '__main__':
    unittest.main()
