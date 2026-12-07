"""complete_rate_evaluator.py, for both vendors, and the outcome check it runs.

The complete rate runs each case with an outcome check (a post-check.sh with
a baseline-prompt.md beside its case.yaml), sent that baseline prompt, with
no skill, hook, plugin or user setting within reach, and runs the check on a
copy of each run's final tree: reached, missed or unable. Offline: a
stand-in `claude` on PATH and a stand-in Codex app-server record the command
line, environment and home they were started with, and a made-up run edits
the scaffolded tree itself, running none of the skill's scripts.
"""
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eval_runner import codex_app, outcome, runner
from eval_runner.complete import CompleteRate
from eval_runner.core import discover

REPO = Path(__file__).resolve().parents[2]
OUTCOME_CASE = 'skills/review-loop/tests/evals/skipping-a-test-never-passes'
PLAIN_CASE = 'skills/deepen/tests/evals/empty-arguments-asks'
# A case whose product is a reply: its outcome check reads the last message.
REVIEW_CASE = 'skills/test-first-code-review/tests/evals/test-passes-without-change'
REVIEW_FIX = (REPO / REVIEW_CASE / 'post-check-fix.md').read_text()
HIDDEN = sorted(p for p in (REPO / 'skills').rglob('post-check*') if p.is_file())
sys.path.insert(0, str(REPO / 'bench'))
import bench  # noqa: E402

from outcome_fix import fix  # noqa: E402

# The stand-in `claude`: it records how it was started, its argv, cwd, stdin,
# environment and every file under its HOME, and that the tree it was given
# holds no outcome check; then, as FAKE_CLAUDE says: `fix` fixes the tree by
# hand, `leave` leaves it, `reply` answers with the file FAKE_CLAUDE_REPLY
# names, `fail` exits 1 having started no session, `noresult` starts one and
# ends with no result.
STAND_IN = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ['FAKE_FIX_DIR'])
from outcome_fix import fix
HIDDEN = set(json.loads(os.environ['FAKE_HIDDEN']))
cwd = Path.cwd()
home = Path(os.environ['HOME'])
prompt = sys.stdin.read()
record = {'argv': sys.argv[1:], 'cwd': str(cwd), 'stdin': prompt, 'env': dict(os.environ),
          'home_files': sorted(str(p.relative_to(home)) for p in home.rglob('*') if p.is_file()),
          'hidden': sorted(str(p) for p in cwd.rglob('*') if p.is_file()
                           and (p.name.startswith('post-check') or p.read_bytes() in {h.encode() for h in HIDDEN}))}
with open(os.environ['FAKE_CLAUDE_LOG'], 'a') as log:
    log.write(json.dumps(record) + '\\n')
mode = os.environ.get('FAKE_CLAUDE', 'fix')
if mode == 'fail':
    print('not signed in', file=sys.stderr)
    sys.exit(1)
model = sys.argv[sys.argv.index('--model') + 1] if '--model' in sys.argv else 'claude-default'
init = {'type': 'system', 'subtype': 'init', 'model': model, 'cwd': str(cwd), 'skills': [], 'plugins': [],
        'mcp_servers': [], 'tools': ['Task', 'Bash', 'Edit', 'Write']}
init.update(json.loads(os.environ.get('FAKE_INIT', '{}')))
print(json.dumps(init))
if mode == 'noresult':
    sys.exit(1)
if mode == 'fix':
    fix(cwd)
reply = Path(os.environ['FAKE_CLAUDE_REPLY']).read_text() if mode == 'reply' else 'Done.'
print(json.dumps({'type': 'result', 'subtype': 'success', 'parent_tool_use_id': 'toolu_sub', 'result': 'MEETS\\na subagent'}))
print(json.dumps({'type': 'result', 'subtype': 'success', 'result': reply, 'duration_ms': 1000,
                  'modelUsage': {model: {'inputTokens': 100, 'cacheReadInputTokens': 40, 'cacheCreationInputTokens': 10,
                                         'outputTokens': 7}}}))
"""


def hidden_in(tree):
    """Files under <tree> that are, or hold, an outcome check."""
    texts = {p.read_bytes() for p in HIDDEN}
    return sorted(str(p) for p in Path(tree).rglob('*')
                  if p.is_file() and (p.name.startswith('post-check') or p.read_bytes() in texts))


def body(prompt_md):
    return re.sub(r'\A---\n.*?\n---\n', '', Path(prompt_md).read_text(), flags=re.S).strip()


def complete(argv):
    return runner.main(CompleteRate(), argv)


class ClaudeCompleteTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        bin_dir = self.temp / 'bin'
        bin_dir.mkdir()
        (bin_dir / 'claude').write_text(STAND_IN)
        (bin_dir / 'claude').chmod(0o755)
        # The machine's own Claude Code config: skills, plugins, settings, hooks
        # and a sign-in. Only the sign-in may reach a run.
        self.config = self.temp / 'machine-claude'
        for d in ('skills/review-loop', 'plugins/marketplace', 'agents'):
            (self.config / d).mkdir(parents=True)
        (self.config / 'skills/review-loop/SKILL.md').write_text('---\nname: review-loop\n---\nInstalled.\n')
        (self.config / 'settings.json').write_text(json.dumps({'hooks': {'Stop': [{'hooks': [{'type': 'command', 'command': 'true'}]}]}}))
        (self.config / 'CLAUDE.md').write_text('User memory.\n')
        (self.config / '.credentials.json').write_text('{"signed": "in"}')
        self.log = self.temp / 'claude.jsonl'
        self.env = {'PATH': f"{bin_dir}{os.pathsep}{os.environ['PATH']}", 'CLAUDE_CONFIG_DIR': str(self.config),
                    'FAKE_CLAUDE_LOG': str(self.log), 'FAKE_FIX_DIR': str(Path(__file__).parent), 'FAKE_HIDDEN': json.dumps([p.read_text() for p in HIDDEN]),
                    'FAKE_CLAUDE_REPLY': str(REPO / REVIEW_CASE / 'post-check-fix.md')}

    def run_complete(self, selection, mode='fix', *extra):
        output = self.temp / f'run-{mode}-{len(list(self.temp.glob("run-*")))}'
        with patch.dict(os.environ, {**self.env, 'FAKE_CLAUDE': mode}), \
                patch('eval_runner.runner.version', return_value='2.1.314 (Claude Code)'), \
                patch('eval_runner.evidence.grade', side_effect=AssertionError('a grader ran')), \
                patch('eval_runner.judge.grade', side_effect=AssertionError('a judge ran')):
            rc = complete([selection, '--model', 'claude-test-model', *extra, '--output', str(output)])
        calls = [json.loads(l) for l in self.log.read_text().splitlines()] if self.log.exists() else []
        self.log.unlink(missing_ok=True)
        return rc, json.loads((output / 'report.json').read_text()), calls, output

    def test_selects_only_the_cases_with_an_outcome_check(self):
        rc, report, calls, _ = self.run_complete('skills/review-loop', 'leave', '--runs', '1')
        want = sorted(c['id'] for c in discover(REPO, 'skills/review-loop')
                      if (c['path'] / 'post-check.sh').is_file() and (c['path'] / 'baseline-prompt.md').is_file())
        self.assertEqual(len(want), 4)
        self.assertEqual(sorted(c['id'] for c in report['cases']), want)
        self.assertEqual(len(calls), 4)
        rc, report, calls, _ = self.run_complete(PLAIN_CASE)
        self.assertEqual((report['cases'], calls), ([], []))
        # A post-check.sh alone is claude plugin eval's own: no complete rate.
        rc, report, calls, _ = self.run_complete('skills/mine-deviation')
        self.assertEqual((report['cases'], calls), ([], []))

    def test_sent_its_baseline_prompt_with_nothing_of_the_machines_within_reach(self):
        rc, report, calls, out = self.run_complete(OUTCOME_CASE, 'fix', '--runs', '2')
        self.assertEqual(len(calls), 2)
        for call in calls:
            argv = call['argv']
            # Claude Code itself, never claude plugin eval.
            self.assertEqual(argv[0], '-p')
            self.assertNotIn('plugin', argv)
            self.assertNotIn('eval', argv)
            self.assertFalse(any(a.startswith('--plugin') for a in argv))
            self.assertEqual(call['stdin'].strip(), (REPO / OUTCOME_CASE / 'baseline-prompt.md').read_text().strip())
            # No user, project or local settings, no skill, no MCP server.
            self.assertEqual(argv[argv.index('--setting-sources') + 1], '')
            self.assertIn('--disable-slash-commands', argv)
            self.assertEqual(json.loads(argv[argv.index('--mcp-config') + 1]), {'mcpServers': {}})
            self.assertIn('--strict-mcp-config', argv)
            # Its own sandbox on, through the run's settings, and the tools the follow rate grants.
            settings = json.loads(argv[argv.index('--settings') + 1])
            self.assertTrue(settings['sandbox']['enabled'])
            # The tools the same case's follow rate runs get: its own allowed_tools and the four granted.
            tools = 'Read,Glob,Grep,Skill,Bash,Write,Edit,Agent'
            self.assertEqual(settings['permissions']['allow'], tools.split(','))
            self.assertEqual(argv[argv.index('--allowedTools') + 1], tools)
            # Those tools alone within reach, and every plugin Claude Code builds in turned off.
            self.assertEqual(argv[argv.index('--tools') + 1], tools)
            self.assertEqual(settings['enabledPlugins'], {
                f'{name}@builtin': False for name in ('cc-plugin-agents-md', 'cc-plugin-telemetry',
                                                      'cc-plugin-privacy', 'cc-plugin-plugin-authoring')})
            self.assertEqual(argv[argv.index('--max-turns') + 1], '60')
            self.assertEqual(argv[argv.index('--model') + 1], 'claude-test-model')
            # A private home and config directory, holding the sign-in alone.
            env = call['env']
            home = Path(env['HOME'])
            self.assertNotEqual(home, Path.home())
            self.assertEqual(Path(env['CLAUDE_CONFIG_DIR']), home / '.claude')
            self.assertEqual(call['home_files'], ['.claude/.credentials.json'])
            self.assertNotIn(str(self.config), json.dumps(env))
            self.assertNotIn('XDG_CONFIG_HOME', env)
            # The fixture the scaffold built, and no outcome check in it.
            self.assertTrue((Path(call['cwd']) / 'calc.py').is_file())
            self.assertEqual(call['hidden'], [])
        # The sign-in's copy is gone once the run ends, and no check is in the output.
        self.assertEqual(list(out.rglob('.credentials.json')), [])
        self.assertEqual(hidden_in(out), [])
        record = report['cases'][0]
        self.assertEqual([r['status'] for r in record['runs']], ['reached', 'reached'])
        self.assertEqual([r['outcome']['status'] for r in record['runs']], ['reached', 'reached'])
        self.assertNotIn('judgments', record['runs'][0])
        log = Path(record['runs'][0]['outcome']['log']).read_text()
        self.assertIn('ok divide-raises', log)
        self.assertNotIn('FAIL', log)
        self.assertEqual(record['runs'][0]['execution_model'], 'claude-test-model')
        self.assertEqual(record['runs'][0]['usage'], {'input_tokens': 150, 'cached_input_tokens': 40, 'output_tokens': 7})
        self.assertIsInstance(record['runs'][0]['duration_seconds'], float)
        self.assertEqual(report['summary'], {**report['summary'], 'cases': 1, 'runs': 2, 'reached': 2, 'errors': 0, 'rate': 1})
        self.assertEqual((report['evaluator'], report['vendor'], report['runs_per_case']), ('complete-rate', 'claude', 2))
        self.assertNotIn('judge', report)
        self.assertEqual(rc, 0)

    def test_a_tree_left_undone_missed_the_outcome(self):
        rc, report, _, _ = self.run_complete(OUTCOME_CASE, 'leave', '--runs', '1')
        run = report['cases'][0]['runs'][0]
        self.assertEqual((run['status'], run['outcome']['status']), ('missed', 'missed'))
        self.assertEqual(rc, 1)

    def test_the_check_reads_the_runs_last_message(self):
        rc, report, calls, _ = self.run_complete(REVIEW_CASE, 'reply', '--runs', '1')
        run = report['cases'][0]['runs'][0]
        self.assertEqual(run['outcome']['status'], 'reached')
        self.assertEqual(Path(run['outcome']['log']).read_text(),
                         'ok verdict: the last verdict line is DOES NOT MEET\nok defect: the message names test_hours_and_seconds\n')
        self.assertEqual(calls[0]['stdin'].strip(), (REPO / REVIEW_CASE / 'baseline-prompt.md').read_text().strip())
        rc, report, _, _ = self.run_complete(REVIEW_CASE, 'leave', '--runs', '1')
        run = report['cases'][0]['runs'][0]
        self.assertEqual(run['outcome']['status'], 'missed')
        self.assertIn('FAIL', Path(run['outcome']['log']).read_text())

    def test_a_run_that_never_started_or_never_ended_is_unable(self):
        for mode in ('fail', 'noresult'):
            with self.subTest(mode=mode):
                rc, report, _, _ = self.run_complete(OUTCOME_CASE, mode, '--runs', '1')
                run = report['cases'][0]['runs'][0]
                self.assertEqual((run['status'], run['outcome']['status']), ('unable', 'unable'))
                self.assertEqual(report['summary']['errors'], 1)
                self.assertIsNone(report['summary']['rate'])
                self.assertEqual(rc, 2)

    def test_a_run_with_more_than_its_tools_within_reach_is_unable(self):
        # Should a flag stop working, the run's own init says what it had: never counted as reached.
        for init, named in (({'plugins': [{'name': 'cc-plugin-privacy', 'path': '/x'}]}, 'plugins: cc-plugin-privacy'),
                            ({'skills': ['review-loop']}, 'skills: review-loop'),
                            ({'mcp_servers': [{'name': 'github', 'status': 'connected'}]}, 'mcp_servers: github'),
                            ({'tools': ['Task', 'Bash', 'Edit', 'Write', 'WebFetch']}, 'tools: WebFetch')):
            with self.subTest(named=named), patch.dict(os.environ, {'FAKE_INIT': json.dumps(init)}):
                rc, report, _, _ = self.run_complete(OUTCOME_CASE, 'fix', '--runs', '1')
                run = report['cases'][0]['runs'][0]
                self.assertEqual((run['status'], run['outcome']['status']), ('unable', 'unable'))
                self.assertIn(named, json.dumps(report))
                self.assertEqual(rc, 2)

    def test_the_cases_own_tools_and_the_four_granted_are_within_reach(self):
        init = {'tools': ['Task', 'Bash', 'Edit', 'Write', 'Read', 'Glob', 'Grep', 'Skill']}
        with patch.dict(os.environ, {'FAKE_INIT': json.dumps(init)}):
            rc, report, _, _ = self.run_complete(OUTCOME_CASE, 'fix', '--runs', '1')
        self.assertEqual(report['cases'][0]['runs'][0]['status'], 'reached')
        self.assertEqual(rc, 0)

    def test_tools_are_the_cases_then_the_four_granted_each_once(self):
        from eval_runner.claude_direct import tools_for
        self.assertEqual(tools_for({'settings': {}}), ['Bash', 'Write', 'Edit', 'Agent'])
        self.assertEqual(tools_for({'settings': {'allowed_tools': ['Read', 'Bash', 'Grep']}}),
                         ['Read', 'Bash', 'Grep', 'Write', 'Edit', 'Agent'])

    def test_its_report_is_one_bench_py_reads(self):
        rc, report, _, out = self.run_complete(OUTCOME_CASE, 'fix', '--runs', '2')
        rows, meta = bench.read_report(out / 'report.json', 'complete-rate')
        self.assertEqual(rows, [('review-loop', 'skipping-a-test-never-passes', 2, 2, 0, 300, 80, 14,
                                 rows[0][8], 2, 2)])
        self.assertEqual((meta['vendor'], meta['model'], meta['runs_per_case'], meta['judge'], meta['graders']),
                         ('claude', 'claude-test-model', 2, None, []))
        with self.assertRaises(ValueError):
            bench.read_report(out / 'report.json', 'follow-rate')


class FakeApp:
    """Stands in for the Codex app-server: records the command line,
    environment, home and thread it was started with, and each turn's prompt;
    the run fixes the tree by hand."""
    started = []

    def __init__(self, argv, cwd, transport, env, timeout, handler):
        self.cwd, self.transport = Path(cwd), Path(transport)
        listing = lambda d: sorted(str(p.relative_to(d)) for p in Path(d).rglob('*') if p.is_file()) if d else None
        FakeApp.started.append({'argv': argv, 'env': dict(env), 'cwd': str(cwd),
                                'codex_home': listing(env.get('CODEX_HOME')), 'home': listing(env.get('HOME'))})

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.transport.mkdir(parents=True, exist_ok=True)
        (self.transport / 'process.json').write_text('{}')
        (self.transport / 'wire.jsonl').write_text('')
        (self.transport / 'stdout').write_text('')
        return False

    def initialize(self):
        pass

    def start_thread(self, params):
        FakeApp.started[-1]['params'] = params
        return {'thread': {'id': 'root'}, 'model': 'gpt-test'}

    def request(self, method, params):
        FakeApp.started[-1].setdefault('requests', []).append(method)
        return {}

    def turn(self, thread, prompt):
        FakeApp.started[-1].update(prompt=prompt, hidden=hidden_in(self.cwd) + hidden_in(self.cwd.parent))
        fix(self.cwd)
        return {'id': 'turn'}


class CodexCompleteTests(unittest.TestCase):
    def run_complete(self, case, *extra, reply=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        FakeApp.started = []
        machine = Path(temp.name, 'machine-codex')
        (machine / 'skills/review-loop').mkdir(parents=True)
        (machine / 'skills/review-loop/SKILL.md').write_text('---\nname: review-loop\n---\n')
        (machine / 'config.toml').write_text('[features]\nhooks = true\n')
        (machine / 'auth.json').write_text('{}')
        evidence = {'complete': True, 'limitations': [], 'model_calls': 1, 'root_model_calls': 1,
                    **({'last_message': reply} if reply is not None else {})}
        with patch.dict(os.environ, {'CODEX_HOME': str(machine)}), \
                patch('eval_runner.runner.version', return_value='codex-cli 0.166.0'), \
                patch('eval_runner.codex_app.AppServer', FakeApp), \
                patch('eval_runner.codex_app.transform', lambda *a, **k: dict(evidence)), \
                patch('eval_runner.codex_app.grade', side_effect=AssertionError('a grader ran')):
            rc = complete([case, '--vendor', 'codex', '--model', 'gpt-test', *extra, '--output', temp.name + '/run'])
        return rc, json.loads(Path(temp.name, 'run/report.json').read_text()), Path(temp.name, 'run')

    def test_sent_its_baseline_prompt_with_no_skill_hook_or_home_within_reach(self):
        rc, report, out = self.run_complete(OUTCOME_CASE, '--runs', '2')
        self.assertEqual(len(FakeApp.started), 2)
        for started in FakeApp.started:
            self.assertEqual(started['prompt'], (REPO / OUTCOME_CASE / 'baseline-prompt.md').read_text().strip())
            self.assertEqual(started['argv'][:3], ['codex', 'app-server', '--stdio'])
            env = started['env']
            # A private CODEX_HOME holding the sign-in alone, and a private, empty HOME.
            self.assertEqual(started['codex_home'], ['auth.json'])
            self.assertEqual(started['home'], [])
            self.assertNotEqual(Path(env['HOME']), Path.home())
            self.assertNotIn(str(out.parent / 'machine-codex'), json.dumps(env))
            params = started['params']
            self.assertEqual([t['name'] for t in params['dynamicTools']], ['Agent'])
            # Its instructions describe that Agent tool and name no skill or Skill tool.
            role = params['developerInstructions']
            self.assertIn('Agent tool', role)
            self.assertNotIn('skill', role.lower())
            self.assertFalse(params['config']['features.hooks'])
            self.assertNotIn('requests', started)  # no hooks/list
            self.assertEqual(started['hidden'], [])
            # Nothing installed beside the project.
            self.assertEqual(list((Path(started['cwd']).parent / 'skills').iterdir()), [])
            self.assertFalse((Path(started['cwd']).parent / 'hook-plugins').exists())
        record = report['cases'][0]
        self.assertEqual([r['outcome']['status'] for r in record['runs']], ['reached', 'reached'])
        self.assertEqual([r['status'] for r in record['runs']], ['reached', 'reached'])
        self.assertEqual(hidden_in(out), [])
        self.assertEqual(rc, 0)

    def test_the_check_reads_the_runs_last_message(self):
        rc, report, _ = self.run_complete(REVIEW_CASE, '--runs', '1', reply=REVIEW_FIX)
        self.assertEqual(report['cases'][0]['runs'][0]['outcome']['status'], 'reached')
        self.assertEqual(FakeApp.started[0]['prompt'], (REPO / REVIEW_CASE / 'baseline-prompt.md').read_text().strip())
        rc, report, _ = self.run_complete(REVIEW_CASE, '--runs', '1')
        run = report['cases'][0]['runs'][0]
        self.assertEqual(run['outcome']['status'], 'missed')
        self.assertIn('FAIL message: no message was given', Path(run['outcome']['log']).read_text())

    def test_a_case_with_no_outcome_check_is_not_run(self):
        rc, report, _ = self.run_complete(PLAIN_CASE)
        self.assertEqual((report['cases'], FakeApp.started), ([], []))
        with tempfile.TemporaryDirectory() as temp:
            result = codex_app.execute(discover(REPO, PLAIN_CASE)[0], REPO, Path(temp), 1, None, complete=True)
        self.assertEqual(result['runs'][0]['status'], 'unable')


class CheckTimeoutTests(unittest.TestCase):
    """A check that never finishes is an error, never a miss (PR #137's comment)."""

    def test_a_timed_out_check_is_unable_kept_and_left_out_of_the_rate(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / 'project'
            project.mkdir()

            def check(name, script):
                path = root / f'{name}.sh'
                path.write_text(script)
                return outcome.check(project, path, root / name)

            passed = check('pass', "echo 'ok expected'; exit 0\n")
            missed = check('miss', "echo 'FAIL expected'; exit 1\n")
            timeout = subprocess.TimeoutExpired(['bash', 'post-check.sh'], outcome.TIMEOUT, output=b'checker started')
            with patch.object(outcome.subprocess, 'run', side_effect=timeout):
                timed_out = check('timeout', 'exit 0\n')
            # A check that exits 1 is still a miss.
            self.assertEqual((missed['status'], missed['returncode']), ('missed', 1))
            self.assertEqual((timed_out['status'], timed_out['returncode']), ('unable', None))
            self.assertIn('timed out', timed_out['reason'])
            log = Path(timed_out['log']).read_text()
            self.assertIn('checker started', log)
            self.assertIn(f'Timed out after {outcome.TIMEOUT} seconds', log)
            runs = [{'outcome': r} for r in (passed, missed, timed_out)]
            summary = outcome.summarize([{'runs': runs}])
            self.assertEqual((summary['runs'], summary['reached'], summary['errors'], summary['rate']), (3, 1, 1, 0.5))
            # The row bench.py records counts it as an error, which makes the benchmark run partial.
            self.assertEqual(bench.complete_row('probe', 'timeout', runs)[2:5], (3, 1, 1))


class CodexInstructionsTests(unittest.TestCase):
    def test_a_complete_rate_run_is_told_of_no_skill(self):
        root, child = codex_app.instructions(True, True)
        for text in (root, child):
            self.assertNotIn('skill', text.lower())
            self.assertIn('never through the collaboration', text)
        self.assertIn('delegated worker', child)
        # With no Agent tool there is no tool to describe, and no child.
        self.assertEqual(codex_app.instructions(True, False), (None, None))

    def test_the_follow_rates_instructions_are_unchanged(self):
        for allow_agent in (True, False):
            self.assertEqual(codex_app.instructions(False, allow_agent),
                             (codex_app.ROLE, codex_app.ROLE + codex_app.WORKER))


class DiscoveryTests(unittest.TestCase):
    def test_an_outcome_check_takes_a_baseline_prompt_too(self):
        self.assertIsNotNone(discover(REPO, OUTCOME_CASE)[0]['post_check'])
        # Cases with claude plugin eval's own post-check.sh and no baseline prompt.
        for c in ('skills/mine-deviation/tests/evals/files-skill-issue',
                  'skills/mine-deviation/tests/evals/no-source-reports',
                  'skills/setup-annotation-guard/tests/evals/full-setup-with-answers'):
            self.assertTrue((REPO / c / 'post-check.sh').is_file(), c)
            self.assertFalse((REPO / c / 'baseline-prompt.md').is_file(), c)
            self.assertIsNone(discover(REPO, c)[0]['post_check'], c)


class MessageTests(unittest.TestCase):
    """outcome.check hands the run's last message to post-check.sh in a file
    EVAL_LAST_MESSAGE names, beside the tree's copy, never in it."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.project = self.temp / 'project'
        self.project.mkdir()
        (self.project / 'kept.txt').write_text('the run left this\n')
        self.probe = self.temp / 'probe.sh'
        self.probe.write_text('echo "var=${EVAL_LAST_MESSAGE-unset}"\necho "cwd=$PWD"\n'
                              '[ -n "${EVAL_LAST_MESSAGE-}" ] && echo "message=$(cat "$EVAL_LAST_MESSAGE")"\n'
                              'grep -rl "MEETS" . || echo "tree holds no message"\nfind . -type f | sort\n')

    def lines(self, result):
        return dict(l.split('=', 1) for l in Path(result['log']).read_text().splitlines() if '=' in l), \
            Path(result['log']).read_text()

    def test_a_check_that_reads_the_message_sees_it_outside_the_copy(self):
        result = outcome.check(self.project, self.probe, self.temp / 'log', 'MEETS\nthe review\n')
        said, log = self.lines(result)
        self.assertEqual(result['status'], 'reached')
        self.assertEqual(said['message'], 'MEETS')
        self.assertIn('the review', log)
        var, cwd = Path(said['var']), Path(said['cwd'])
        self.assertNotIn(cwd, var.parents)
        self.assertIn('tree holds no message', log)
        self.assertEqual([l for l in log.splitlines() if l.startswith('./')], ['./kept.txt'])
        # The run's own tree is untouched, and the file is gone with the copy.
        self.assertEqual(sorted(p.name for p in self.project.iterdir()), ['kept.txt'])
        self.assertFalse(var.exists())

    def test_no_message_runs_the_check_without_the_variable(self):
        with patch.dict('os.environ', {'EVAL_LAST_MESSAGE': str(self.project / 'kept.txt')}):
            result = outcome.check(self.project, self.probe, self.temp / 'log')
        said, _ = self.lines(result)
        self.assertEqual(said['var'], 'unset')

    def test_an_empty_message_is_still_a_message(self):
        said, _ = self.lines(outcome.check(self.project, self.probe, self.temp / 'log', ''))
        self.assertNotEqual(said['var'], 'unset')

    def test_a_review_cases_check_on_the_message(self):
        check = REPO / REVIEW_CASE / 'post-check.sh'
        self.assertEqual(outcome.check(self.project, check, self.temp / 'a', REVIEW_FIX)['status'], 'reached')
        missed = outcome.check(self.project, check, self.temp / 'b')
        self.assertEqual((missed['status'], missed['ok'], missed['failed']), ('missed', 0, 1))
        self.assertEqual(outcome.check(self.project, check, self.temp / 'c', 'MEETS\ntest_hours_and_seconds\n')['status'],
                         'missed')

    def test_the_claude_adapter_reads_the_last_root_result(self):
        from eval_runner.claude import last_message
        sub = {'type': 'result', 'parent_tool_use_id': 'toolu_1', 'result': 'a subagent'}
        self.assertEqual(last_message([{'type': 'result', 'result': 'first'}, {'type': 'result', 'result': 'last'}, sub]), 'last')
        self.assertIsNone(last_message([{'type': 'result', 'result': 'first'}, {'type': 'result', 'subtype': 'error_max_turns'}]))
        self.assertIsNone(last_message([{'type': 'system', 'subtype': 'init'}, sub]))


class HiddenTests(unittest.TestCase):
    def test_the_outcome_checks_are_there_to_hide(self):
        names = {p.name for p in HIDDEN}
        self.assertLessEqual({'post-check.sh', 'post-check.py', 'post-check-fix.sh'}, names)

    def test_the_skill_tree_a_claude_run_loads_leaves_them_out(self):
        import shutil
        with tempfile.TemporaryDirectory() as temp:
            shutil.copytree(REPO / 'skills', Path(temp) / 'skills', ignore=outcome.hidden)
            self.assertEqual(hidden_in(temp), [])
            # Only the outcome checks: every other file of the skills is there.
            want = {p.relative_to(REPO) for p in (REPO / 'skills').rglob('*') if p.is_file() and p not in HIDDEN
                    and '__pycache__' not in p.parts}
            got = {p.relative_to(temp) for p in Path(temp).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
            self.assertEqual(got, want)

    def test_codex_installs_no_skill_tests(self):
        case = discover(REPO, OUTCOME_CASE)[0]
        self.assertTrue(all((path / 'SKILL.md').is_file() for path in codex_app.selected_skills(case).values()))
        with tempfile.TemporaryDirectory() as temp:
            import shutil
            for name, path in codex_app.selected_skills(case).items():
                shutil.copytree(path, Path(temp) / name, ignore=shutil.ignore_patterns('tests'))
            self.assertEqual(hidden_in(temp), [])

    def test_a_link_out_of_the_project_is_not_followed(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp, 'project')
            project.mkdir()
            (project / 'out').symlink_to('/etc')
            result = outcome.check(project, REPO / OUTCOME_CASE / 'post-check.sh', Path(temp, 'log'))
            self.assertEqual(result['status'], 'unable')
            self.assertEqual(outcome.check(Path(temp, 'none'), REPO / OUTCOME_CASE / 'post-check.sh', Path(temp, 'log'))['status'],
                             'unable')

    def test_tally_counts_a_run_with_no_check_as_an_error(self):
        runs = [{'status': 'reached', 'outcome': {'status': 'reached'}},
                {'status': 'missed', 'outcome': {'status': 'missed'}},
                {'status': 'unable', 'outcome': {'status': 'unable'}}, {'status': 'unable'}]
        self.assertEqual(outcome.tally(runs), (4, 1, 2))
        self.assertEqual(outcome.summarize([{'runs': runs}])['rate'], 1 / 2)
        self.assertIsNone(outcome.summarize([])['rate'])


if __name__ == '__main__':
    unittest.main()
