"""A Codex period's own judge: three votes, each a fresh Codex app-server
thread on the pinned judge model, with no tools. Offline: a stand-in app-server."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import evals
from eval_runner import codex_app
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
            profile('codex', 'evidence-v2')


class CodexTransportTests(unittest.TestCase):
    def main(self, *extra):
        with tempfile.TemporaryDirectory() as temp, patch('sys.stderr'):
            return evals.main(['skills/deepen', '--output', temp + '/run', *extra])

    def test_refused_but_for_a_native_codex_run(self):
        for extra in (['--backend', 'claude'], ['--backend', 'codex', '--judge-profile', 'evidence-v2'],
                      ['--backend', 'codex', '--regrade-agent-trace', 'report.json', '--model', 'override']):
            with self.assertRaises(SystemExit):
                self.main('--judge-transport', 'codex', *extra)

    def test_the_codex_adapter_takes_only_the_codex_judge(self):
        case = discover(REPO, CASE)[0]
        with tempfile.TemporaryDirectory() as temp, patch('eval_runner.codex_app.AppServer') as server:
            server.side_effect = ProtocolError('no model here')
            result = codex_app.execute(case, REPO, Path(temp), 1, None, 'codex', judge_transport='codex')
            other = codex_app.execute(case, REPO, Path(temp, 'b'), 1, None, 'haiku', judge_transport='codex')
        self.assertEqual(result['judge']['transport'], 'codex')
        self.assertEqual(result['judge']['model'], CODEX_JUDGE_MODEL)
        self.assertEqual(server.call_count, 1)
        self.assertEqual(other['runs'][0]['status'], 'unable')
        self.assertIn('Judge model override', json.dumps(other))

    def test_report_names_the_codex_judge(self):
        def execute(case, repo, dest, runs, model, judge, **kwargs):
            self.assertEqual((judge, kwargs['judge_transport']), ('codex', 'codex'))
            return {'runs': [{'status': 'unable', 'score': None, 'judgments': []}] * runs, 'execution_model': [None] * runs}
        with tempfile.TemporaryDirectory() as temp:
            with patch('evals.version', return_value=BACKEND_VERSIONS['codex']), \
                    patch('eval_runner.codex_app.execute', side_effect=execute):
                evals.main(['skills/deepen', '--backend', 'codex', '--judge-transport', 'codex', '--output', temp + '/run'])
            report = json.loads(Path(temp, 'run/report.json').read_text())
        self.assertEqual(report['judge'], {'profile': 'native', 'transport': 'codex', 'model': CODEX_JUDGE_MODEL})


if __name__ == '__main__':
    unittest.main()
