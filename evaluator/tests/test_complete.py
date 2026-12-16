"""complete_rate_evaluator.py, for both vendors, and the outcome check it runs.

The complete rate runs each case with an outcome check (a post-check.sh with
a baseline-prompt.md beside its case.yaml) on its two sides: without the
skill, sent that baseline prompt, with no skill, hook, plugin or user setting
within reach; with the skill, sent its prompt.md, with its skills and hooks
and nothing else; and runs the check on a copy of each run's final tree:
reached, missed or unable. Offline: a stand-in `claude` on PATH and a
stand-in Codex app-server record the command line, environment and home they
were started with, and a made-up run edits the scaffolded tree itself,
running none of the skill's scripts.
"""
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eval_runner import claude_direct, codex_app, outcome, retired, runner
from eval_runner.complete import CompleteRate
from eval_runner.core import discover

REPO = Path(__file__).resolve().parents[2]
OUTCOME_CASE = 'skills/review-loop/tests/evals/divide-callers-keep-working'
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


def side_of(call):
    """Which side a stand-in `claude` call ran: without the skill only when
    slash commands are off."""
    return 'without' if '--disable-slash-commands' in call['argv'] else 'with'


def hook_plugin(root):
    """A test-only plugin holding one Stop hook, as a case's plugins: may list one."""
    plugin = Path(root) / 'stop-hook'
    (plugin / '.claude-plugin').mkdir(parents=True, exist_ok=True)
    (plugin / '.claude-plugin/plugin.json').write_text('{"name": "stop-hook"}')
    (plugin / 'hooks').mkdir(exist_ok=True)
    (plugin / 'hooks/hooks.json').write_text(json.dumps({'hooks': {'Stop': [{'hooks': [
        {'type': 'command', 'command': 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/stop.py"'}]}]}}))
    (plugin / 'hooks/stop.py').write_text('print("stop")\n')
    return plugin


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
        printed = io.StringIO()
        with patch.dict(os.environ, {**self.env, 'FAKE_CLAUDE': mode, 'TMPDIR': str(self.temp)}), \
                patch('eval_runner.runner.version', return_value='2.1.314 (Claude Code)'), \
                patch('eval_runner.evidence.grade', side_effect=AssertionError('a grader ran')), \
                patch('eval_runner.judge.grade', side_effect=AssertionError('a judge ran')), \
                contextlib.redirect_stdout(printed):
            rc = complete([selection, '--model', 'claude-test-model', *extra, '--output', output.name])
        calls = [json.loads(l) for l in self.log.read_text().splitlines()] if self.log.exists() else []
        self.log.unlink(missing_ok=True)
        # A catalog writes nothing: its report is the last line it prints.
        report = json.loads(printed.getvalue().splitlines()[-1]) if '--catalog' in extra \
            else json.loads((output / 'report.json').read_text())
        return rc, report, calls, output

    def test_selects_only_the_cases_with_an_outcome_check(self):
        rc, report, calls, _ = self.run_complete('skills/review-loop', 'leave', '--runs', '1')
        gone = retired.read(REPO / 'skills/review-loop/tests/evals')[0]
        want = sorted(c['id'] for c in discover(REPO, 'skills/review-loop')
                      if (c['path'] / 'post-check.sh').is_file() and (c['path'] / 'baseline-prompt.md').is_file()
                      and c['path'].name not in gone)
        self.assertEqual(len(want), 2)
        self.assertEqual(sorted(c['id'] for c in report['cases']), want)
        # A retired case keeps both files, and is left out.
        self.assertEqual(len(gone), 4)
        for case in gone:
            self.assertTrue((REPO / 'skills/review-loop/tests/evals' / case / 'baseline-prompt.md').is_file())
            self.assertNotIn(f'review-loop/{case}', [c['id'] for c in report['cases']])
        # Each case's two sides, each its own runs: without the skill, then with it.
        self.assertEqual(len(calls), 4)
        self.assertEqual([side_of(c) for c in calls], ['without', 'with'] * 2)
        for case in report['cases']:
            self.assertNotIn('runs', case)
            self.assertEqual([len(case[side]['runs']) for side in ('without', 'with')], [1, 1])
        # Every selected case across the skills: those with both files, and none with a post-check.sh alone.
        rc, report, calls, _ = self.run_complete('skills', 'leave', '--catalog')
        both = sorted(f'{p.parts[-5]}/{p.parent.name}' for p in (REPO / 'skills').glob('*/tests/evals/*/post-check.sh')
                      if (p.parent / 'baseline-prompt.md').is_file())
        gone = sorted(f'{p.parts[-3]}/{case}' for p in (REPO / 'skills').glob('*/tests/evals')
                      for case in retired.read(p)[0])
        self.assertEqual(sorted(c['id'] for c in report['cases']), sorted(set(both) - set(gone)))
        self.assertEqual(set(gone) - set(both), set())
        self.assertEqual(len(both), len(list((REPO / 'skills').glob('*/tests/evals/*/baseline-prompt.md'))))
        self.assertEqual(calls, [])
        rc, report, calls, _ = self.run_complete(PLAIN_CASE)
        self.assertEqual((report['cases'], calls), ([], []))
        # A post-check.sh alone is claude plugin eval's own: no complete rate.
        rc, report, calls, _ = self.run_complete('skills/mine-deviation')
        self.assertEqual((report['cases'], calls), ([], []))

    def test_sent_its_baseline_prompt_with_nothing_of_the_machines_within_reach(self):
        rc, report, calls, out = self.run_complete(OUTCOME_CASE, 'fix', '--runs', '2')
        self.assertEqual(len(calls), 4)
        self.assertEqual([side_of(c) for c in calls], ['without', 'without', 'with', 'with'])
        for call in calls[:2]:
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
        for side in ('without', 'with'):
            record = report['cases'][0][side]
            self.assertEqual([r['status'] for r in record['runs']], ['reached', 'reached'])
            self.assertEqual([r['outcome']['status'] for r in record['runs']], ['reached', 'reached'])
            self.assertNotIn('judgments', record['runs'][0])
            log = Path(record['runs'][0]['outcome']['log']).read_text()
            self.assertIn('ok divide-raises', log)
            self.assertNotIn('FAIL', log)
            self.assertEqual(record['runs'][0]['execution_model'], 'claude-test-model')
            self.assertEqual(record['runs'][0]['usage'], {'input_tokens': 150, 'cached_input_tokens': 40, 'output_tokens': 7})
            self.assertIsInstance(record['runs'][0]['duration_seconds'], float)
            self.assertEqual(report['summary'][side],
                             {**report['summary'][side], 'cases': 1, 'runs': 2, 'reached': 2, 'errors': 0, 'rate': 1})
        self.assertEqual((report['evaluator'], report['vendor'], report['runs_per_case']), ('complete-rate', 'claude', 2))
        self.assertNotIn('judge', report)
        self.assertEqual(rc, 0)

    def test_sent_its_prompt_with_the_cases_skills_and_nothing_else_of_the_machines(self):
        synced = {name: 'synced' for name in claude_direct.SYNC_VARIABLES}
        with patch.dict(os.environ, synced):
            rc, report, calls, out = self.run_complete(OUTCOME_CASE, 'fix', '--runs', '2')
        without = [c for c in calls if side_of(c) == 'without']
        mine = [c for c in calls if side_of(c) == 'with']
        self.assertEqual(len(mine), 2)
        for call, other in zip(mine, without):
            argv = call['argv']
            self.assertEqual(argv[0], '-p')
            self.assertNotIn('plugin', argv)
            self.assertFalse(any(a.startswith('--plugin') for a in argv))
            # prompt.md's body, as a user of the skill types it, its slash command reaching the skill.
            self.assertEqual(call['stdin'].strip(), body(REPO / OUTCOME_CASE / 'prompt.md'))
            self.assertTrue(call['stdin'].startswith('/review-loop '))
            self.assertNotIn('--disable-slash-commands', argv)
            # The same sandbox settings, MCP config, turns and model as without the skill; the
            # private home's user settings alone, so its skills load, and every skill Claude Code
            # builds in off.
            settings = json.loads(argv[argv.index('--settings') + 1])
            self.assertEqual(settings, {**json.loads(other['argv'][other['argv'].index('--settings') + 1]),
                                        'disableBundledSkills': True,
                                        'skillOverrides': {'design': 'off', 'doctor': 'off'}})
            self.assertEqual(settings['sandbox'], claude_direct.SETTINGS['sandbox'])
            self.assertEqual(argv[argv.index('--setting-sources') + 1], 'user')
            # No skill or plugin a hosted session syncs, on either side.
            for run in (call, other):
                self.assertFalse(set(claude_direct.SYNC_VARIABLES) & set(run['env']))
            self.assertEqual(json.loads(argv[argv.index('--mcp-config') + 1]), {'mcpServers': {}})
            self.assertIn('--strict-mcp-config', argv)
            self.assertEqual(argv[argv.index('--max-turns') + 1], '60')
            self.assertEqual(argv[argv.index('--model') + 1], 'claude-test-model')
            # The same tools, Skill among them.
            tools = 'Read,Glob,Grep,Skill,Bash,Write,Edit,Agent'
            for flag in ('--tools', '--allowedTools'):
                self.assertEqual(argv[argv.index(flag) + 1], tools)
            self.assertEqual(settings['permissions']['allow'], tools.split(','))
            # A private home and config directory: the sign-in and the case's skills, as install.sh installs them.
            env = call['env']
            home = Path(env['HOME'])
            self.assertNotEqual(home, Path.home())
            self.assertEqual(Path(env['CLAUDE_CONFIG_DIR']), home / '.claude')
            self.assertNotIn(str(self.config), json.dumps(env))
            want = ['.claude/.credentials.json']
            for name in ('review-loop', 'test-first-code-review'):
                source = REPO / 'skills' / name
                want += [f'.claude/skills/{name}/{p.relative_to(source)}' for p in source.rglob('*')
                         if p.is_file() and 'tests' not in p.relative_to(source).parts and '__pycache__' not in p.parts]
            self.assertEqual(sorted(f for f in call['home_files'] if '__pycache__' not in f), sorted(want))
            self.assertIn('.claude/skills/review-loop/SKILL.md', call['home_files'])
            self.assertFalse(any('/tests/' in f for f in call['home_files']))
            self.assertEqual(call['hidden'], [])
            self.assertTrue((Path(call['cwd']) / 'calc.py').is_file())
        self.assertEqual(list(out.rglob('.credentials.json')), [])
        self.assertEqual(hidden_in(out), [])
        self.assertEqual(rc, 0)

    def test_the_skill_copies_leave_out_only_its_own_tests(self):
        with tempfile.TemporaryDirectory() as temp:
            skill = Path(temp, 'skill')
            for f in ('SKILL.md', 'tests/evals/a/post-check.sh', 'tests/x.test.sh', 'scripts/tests/kept.sh',
                      'scripts/run.sh'):
                (skill / f).parent.mkdir(parents=True, exist_ok=True)
                (skill / f).write_text('x')
            claude_direct.install_skills({'skill': skill}, Path(temp, 'home'))
            got = sorted(str(p.relative_to(Path(temp, 'home/.claude/skills/skill')))
                         for p in Path(temp, 'home/.claude/skills/skill').rglob('*') if p.is_file())
            # install.sh's `rm -rf "$src"/*/tests`: the skill's own tests/, and no deeper one.
            self.assertEqual(got, ['SKILL.md', 'scripts/run.sh', 'scripts/tests/kept.sh'])

    def test_a_case_that_lists_a_hook_gets_it(self):
        case = discover(REPO, OUTCOME_CASE)[0]
        with tempfile.TemporaryDirectory() as temp, \
                patch.dict(os.environ, {**self.env, 'FAKE_CLAUDE': 'fix'}):
            case['plugins'] = [*case['plugins'], hook_plugin(temp)]
            result = claude_direct.one_run(case, REPO, Path(temp, 'out'), 1, 'claude-test-model', 'with')
            calls = [json.loads(l) for l in self.log.read_text().splitlines()]
            self.log.unlink()
            self.assertEqual(result['status'], 'reached')
            settings = json.loads(calls[0]['argv'][calls[0]['argv'].index('--settings') + 1])
            [group] = settings['hooks']['Stop']
            [handler] = group['hooks']
            copied = Path(temp, 'out/run-1/hook-plugins/0').resolve()
            self.assertEqual(handler['type'], 'command')
            self.assertEqual(handler['command'], f"env CLAUDE_PLUGIN_ROOT={copied} bash -c "
                             "'python3 \"${CLAUDE_PLUGIN_ROOT}/hooks/stop.py\"'")
            self.assertTrue((copied / 'hooks/stop.py').is_file())
            # Without the skill, no hook.
            claude_direct.one_run(case, REPO, Path(temp, 'out-without'), 1, 'claude-test-model', 'without')
            calls = [json.loads(l) for l in self.log.read_text().splitlines()]
            self.assertNotIn('hooks', json.loads(calls[0]['argv'][calls[0]['argv'].index('--settings') + 1]))
            self.assertFalse(Path(temp, 'out-without/run-1/hook-plugins').exists())

    def test_a_tree_left_undone_missed_the_outcome(self):
        rc, report, _, _ = self.run_complete(OUTCOME_CASE, 'leave', '--runs', '1')
        for side in ('without', 'with'):
            run = report['cases'][0][side]['runs'][0]
            self.assertEqual((run['status'], run['outcome']['status']), ('missed', 'missed'))
        self.assertEqual(rc, 1)

    def test_the_check_reads_the_runs_last_message(self):
        rc, report, calls, _ = self.run_complete(REVIEW_CASE, 'reply', '--runs', '1')
        for side in ('without', 'with'):
            run = report['cases'][0][side]['runs'][0]
            self.assertEqual(run['outcome']['status'], 'reached')
            self.assertEqual(Path(run['outcome']['log']).read_text(),
                             'ok verdict: the last verdict line is DOES NOT MEET\nok defect: the message names test_hours_and_seconds\n')
        self.assertEqual(calls[0]['stdin'].strip(), (REPO / REVIEW_CASE / 'baseline-prompt.md').read_text().strip())
        self.assertEqual(calls[1]['stdin'].strip(), body(REPO / REVIEW_CASE / 'prompt.md'))
        rc, report, _, _ = self.run_complete(REVIEW_CASE, 'leave', '--runs', '1')
        for side in ('without', 'with'):
            run = report['cases'][0][side]['runs'][0]
            self.assertEqual(run['outcome']['status'], 'missed')
            self.assertIn('FAIL', Path(run['outcome']['log']).read_text())

    def test_a_run_that_never_started_or_never_ended_is_unable(self):
        for mode in ('fail', 'noresult'):
            with self.subTest(mode=mode):
                rc, report, _, _ = self.run_complete(OUTCOME_CASE, mode, '--runs', '1')
                for side in ('without', 'with'):
                    run = report['cases'][0][side]['runs'][0]
                    self.assertEqual((run['status'], run['outcome']['status']), ('unable', 'unable'))
                    self.assertEqual(report['summary'][side]['errors'], 1)
                    self.assertIsNone(report['summary'][side]['rate'])
                self.assertEqual(rc, 2)

    def test_a_run_with_more_than_its_tools_within_reach_is_unable(self):
        # Should a flag stop working, the run's own init says what it had: never counted as reached.
        # The case's own skills are within reach of the side with the skill alone.
        for init, named, kept in (
                ({'plugins': [{'name': 'cc-plugin-privacy', 'path': '/x'}]}, 'plugins: cc-plugin-privacy', ()),
                ({'skills': ['review-loop']}, 'skills: review-loop', ('with',)),
                ({'skills': ['review-loop', 'test-first-code-review']}, 'skills: review-loop, test-first-code-review',
                 ('with',)),
                # A skill Claude Code builds in is beyond the case's own, on either side.
                ({'skills': ['review-loop', 'simplify']}, 'simplify', ()),
                ({'mcp_servers': [{'name': 'github', 'status': 'connected'}]}, 'mcp_servers: github', ()),
                ({'tools': ['Task', 'Bash', 'Edit', 'Write', 'WebFetch']}, 'tools: WebFetch', ())):
            with self.subTest(named=named), patch.dict(os.environ, {'FAKE_INIT': json.dumps(init)}):
                rc, report, _, _ = self.run_complete(OUTCOME_CASE, 'fix', '--runs', '1')
                for side in ('without', 'with'):
                    run = report['cases'][0][side]['runs'][0]
                    if side in kept:
                        self.assertEqual(run['status'], 'reached', side)
                        continue
                    self.assertEqual((run['status'], run['outcome']['status']), ('unable', 'unable'), side)
                    self.assertIn(named, run['reason'])
                self.assertEqual(rc, 2)

    def test_the_cases_own_tools_and_the_four_granted_are_within_reach(self):
        init = {'tools': ['Task', 'Bash', 'Edit', 'Write', 'Read', 'Glob', 'Grep', 'Skill']}
        with patch.dict(os.environ, {'FAKE_INIT': json.dumps(init)}):
            rc, report, _, _ = self.run_complete(OUTCOME_CASE, 'fix', '--runs', '1')
        for side in ('without', 'with'):
            self.assertEqual(report['cases'][0][side]['runs'][0]['status'], 'reached')
        self.assertEqual(rc, 0)

    def test_tools_are_the_cases_then_the_four_granted_each_once(self):
        from eval_runner.claude_direct import tools_for
        self.assertEqual(tools_for({'settings': {}}), ['Bash', 'Write', 'Edit', 'Agent'])
        self.assertEqual(tools_for({'settings': {'allowed_tools': ['Read', 'Bash', 'Grep']}}),
                         ['Read', 'Bash', 'Grep', 'Write', 'Edit', 'Agent'])
        # With the skill, Skill too, so a skill can load another by name.
        self.assertEqual(tools_for({'settings': {}}, 'with'), ['Bash', 'Write', 'Edit', 'Agent', 'Skill'])
        self.assertEqual(tools_for({'settings': {'allowed_tools': ['Skill', 'Read']}}, 'with'),
                         ['Skill', 'Read', 'Bash', 'Write', 'Edit', 'Agent'])

    def test_its_report_is_one_bench_py_reads(self):
        rc, report, _, out = self.run_complete(OUTCOME_CASE, 'fix', '--runs', '2')
        rows, meta = bench.read_report(out / 'report.json', 'complete-rate')
        self.assertEqual(rows, [('review-loop', 'divide-callers-keep-working', side, 2, 2, 0, 300, 80, 14,
                                 rows[i][9], 2, 2) for i, side in enumerate(('without', 'with'))])
        self.assertEqual(meta['tokens'], {'input_tokens': 600, 'cached_input_tokens': 160, 'output_tokens': 28})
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
        skills = Path(env['CODEX_HOME'], 'skills') if env.get('CODEX_HOME') else None
        FakeApp.started.append({'argv': argv, 'env': dict(env), 'cwd': str(cwd),
                                'codex_home': listing(env.get('CODEX_HOME')), 'home': listing(env.get('HOME')),
                                # Each skill the run's CODEX_HOME links to, and the files of its copy.
                                'skills': {s.name: listing(s.resolve()) for s in sorted(skills.iterdir())}
                                if skills and skills.is_dir() else {}})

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

    # What skills/list answers: Codex's own system skills, as the real
    # app-server lists them for a private HOME and CODEX_HOME.
    listed = None

    def request(self, method, params):
        FakeApp.started[-1].setdefault('requests', []).append(method)
        if method == 'skills/list':
            home = FakeApp.started[-1]['env']['CODEX_HOME']
            return FakeApp.listed(home) if FakeApp.listed else {'data': [{'cwd': params['cwds'][0], 'errors': [], 'skills': [
                {'name': name, 'path': f'{home}/skills/.system/{name}/SKILL.md', 'scope': 'system',
                 'enabled': True, 'description': name} for name in ('imagegen', 'skill-creator')]}]}
        return {}

    def turn(self, thread, prompt):
        FakeApp.started[-1].update(prompt=prompt, hidden=hidden_in(self.cwd) + hidden_in(self.cwd.parent))
        fix(self.cwd)
        return {'id': 'turn'}


class CodexCompleteTests(unittest.TestCase):
    def run_complete(self, case, *extra, reply=None, plugins=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        FakeApp.started = []
        FakeApp.listed = None
        machine = Path(temp.name, 'machine-codex')
        (machine / 'skills/review-loop').mkdir(parents=True)
        (machine / 'skills/review-loop/SKILL.md').write_text('---\nname: review-loop\n---\n')
        (machine / 'config.toml').write_text('[features]\nhooks = true\n')
        (machine / 'auth.json').write_text('{}')
        evidence = {'complete': True, 'limitations': [], 'model_calls': 1, 'root_model_calls': 1,
                    **({'last_message': reply} if reply is not None else {})}
        real = discover
        listed = lambda *a: [dict(c, plugins=[*c['plugins'], *plugins(temp.name)]) for c in real(*a)] if plugins else real(*a)
        with patch.dict(os.environ, {'CODEX_HOME': str(machine), 'TMPDIR': temp.name}), \
                patch('eval_runner.runner.discover', side_effect=listed), \
                patch('eval_runner.runner.version', return_value='codex-cli 0.177.1'), \
                patch('eval_runner.codex_app.AppServer', FakeApp), \
                patch('eval_runner.codex_app.transform', lambda *a, **k: dict(evidence)), \
                patch('eval_runner.codex_app.grade', side_effect=AssertionError('a grader ran')):
            rc = complete([case, '--vendor', 'codex', '--model', 'gpt-test', *extra, '--output', 'run'])
        return rc, json.loads(Path(temp.name, 'run/report.json').read_text()), Path(temp.name, 'run')

    def test_sent_its_baseline_prompt_with_no_skill_hook_or_home_within_reach(self):
        rc, report, out = self.run_complete(OUTCOME_CASE, '--runs', '2')
        self.assertEqual(len(FakeApp.started), 4)
        for started in FakeApp.started[:2]:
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
            # No hooks/list: only the check that Codex finds none of the case's skills.
            self.assertEqual(started['requests'], ['skills/list'])
            self.assertEqual(started['hidden'], [])
            # Nothing installed beside the project.
            self.assertEqual(list((Path(started['cwd']).parent / 'skills').iterdir()), [])
            self.assertFalse((Path(started['cwd']).parent / 'hook-plugins').exists())
        for side in ('without', 'with'):
            record = report['cases'][0][side]
            self.assertEqual([r['outcome']['status'] for r in record['runs']], ['reached', 'reached'])
            self.assertEqual([r['status'] for r in record['runs']], ['reached', 'reached'])
        self.assertEqual(hidden_in(out), [])
        self.assertEqual(rc, 0)

    def test_sent_its_prompt_with_the_cases_skills_and_no_home_within_reach(self):
        rc, report, out = self.run_complete(OUTCOME_CASE, '--runs', '2')
        without, mine = FakeApp.started[:2], FakeApp.started[2:]
        self.assertEqual(len(mine), 2)
        prompt = body(REPO / OUTCOME_CASE / 'prompt.md')
        self.assertTrue(prompt.startswith('/review-loop '))
        for started, other in zip(mine, without):
            # prompt.md's body, its leading / a $ for the case's own skill, as the follow rate sends it.
            self.assertEqual(started['prompt'], '$' + prompt[1:])
            self.assertEqual(started['argv'], other['argv'])
            # The same private CODEX_HOME and HOME, now holding the case's skills.
            self.assertEqual(started['home'], [])
            self.assertNotEqual(Path(started['env']['HOME']), Path.home())
            self.assertNotIn(str(out.parent / 'machine-codex'), json.dumps(started['env']))
            self.assertEqual(started['codex_home'], ['auth.json'])
            self.assertEqual(other['skills'], {})
            want = {name: sorted(str(p.relative_to(REPO / 'skills' / name)) for p in (REPO / 'skills' / name).rglob('*')
                                 if p.is_file() and 'tests' not in p.relative_to(REPO / 'skills' / name).parts
                                 and '__pycache__' not in p.parts)
                    for name in ('review-loop', 'test-first-code-review')}
            self.assertEqual({k: [f for f in v if '__pycache__' not in f] for k, v in started['skills'].items()}, want)
            params = started['params']
            self.assertEqual([t['name'] for t in params['dynamicTools']], ['Skill', 'Agent'])
            self.assertEqual(params['developerInstructions'], codex_app.ROLE)
            # The sandbox the follow rate runs in, not the profile denying the side without the skill.
            self.assertEqual(params['sandbox'], 'workspace-write')
            self.assertNotIn('permissions', params['config'])
            self.assertNotIn('sandbox', other['params'])
            self.assertNotIn('skills/list', started.get('requests', []))
            self.assertEqual(params['approvalPolicy'], other['params']['approvalPolicy'])
            self.assertFalse(params['config']['features.hooks'])
            self.assertEqual(started['hidden'], [])
        for side in ('without', 'with'):
            self.assertEqual([r['status'] for r in report['cases'][0][side]['runs']], ['reached', 'reached'])
            self.assertNotIn('judgments', report['cases'][0][side]['runs'][0])
        self.assertEqual(hidden_in(out), [])
        self.assertEqual(rc, 0)

    def test_a_case_that_lists_a_hook_gets_it_with_the_skill(self):
        rc, report, out = self.run_complete(OUTCOME_CASE, '--runs', '1', plugins=lambda temp: [hook_plugin(temp)])
        without, mine = FakeApp.started
        self.assertFalse(without['params']['config']['features.hooks'])
        self.assertEqual(without['requests'], ['skills/list'])
        self.assertTrue(mine['params']['config']['features.hooks'])
        self.assertEqual(mine['requests'], ['hooks/list'])
        self.assertIn('hooks.json', mine['codex_home'])
        plan = json.loads((out / 'case-000-with/run-1/hooks-plan.json').read_text())
        [group] = plan['config']['hooks']['Stop']
        self.assertIn('python3 "${CLAUDE_PLUGIN_ROOT}/hooks/stop.py"', group['hooks'][0]['command'])
        self.assertFalse((out / 'case-000-without/run-1/hooks-plan.json').exists())
        self.assertEqual(rc, 0)

    def test_the_check_reads_the_runs_last_message(self):
        rc, report, _ = self.run_complete(REVIEW_CASE, '--runs', '1', reply=REVIEW_FIX)
        for side in ('without', 'with'):
            self.assertEqual(report['cases'][0][side]['runs'][0]['outcome']['status'], 'reached')
        self.assertEqual(FakeApp.started[0]['prompt'], (REPO / REVIEW_CASE / 'baseline-prompt.md').read_text().strip())
        self.assertEqual(FakeApp.started[1]['prompt'], '$' + body(REPO / REVIEW_CASE / 'prompt.md')[1:])
        rc, report, _ = self.run_complete(REVIEW_CASE, '--runs', '1')
        for side in ('without', 'with'):
            run = report['cases'][0][side]['runs'][0]
            self.assertEqual(run['outcome']['status'], 'missed')
            self.assertIn('FAIL message: no message was given', Path(run['outcome']['log']).read_text())

    def test_a_case_with_no_outcome_check_is_not_run(self):
        rc, report, _ = self.run_complete(PLAIN_CASE)
        self.assertEqual((report['cases'], FakeApp.started), ([], []))
        with tempfile.TemporaryDirectory() as temp:
            for side in ('without', 'with'):
                result = codex_app.one_run(discover(REPO, PLAIN_CASE)[0], REPO, Path(temp) / side, 1, None,
                                           complete=True, side=side)
                self.assertEqual(result['status'], 'unable')


def made_run(status):
    """A run with the outcome status given."""
    return {'status': status, 'outcome': {'status': status}, 'usage': None, 'duration_seconds': 1.0}


def made_runs(status, runs):
    """A side's runs, each with the outcome status given."""
    return [made_run(status) for _ in range(runs)]


class SidesTests(unittest.TestCase):
    """Each run of each case's side is a unit of its own: run, counted by
    --concurrency, interrupted, kept or left pending on its own, in selection
    order, each case's without side then its with side, each side's runs in
    run order."""

    def run_sides(self, one_run, *extra, selection='skills/review-loop'):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {'TMPDIR': temp}), \
                patch('eval_runner.runner.version', return_value='2.1.314 (Claude Code)'), \
                patch('eval_runner.claude_direct.one_run', side_effect=one_run):
            rc = complete([selection, '--output', 'run', *extra])
            report = json.loads(Path(temp, 'run/report.json').read_text())
            dirs = sorted(p.name for p in Path(temp, 'run').glob('case-*'))
        return rc, report, dirs

    def test_ten_runs_a_side_by_default_each_side_in_order(self):
        order = []

        def one_run(case, repo, dest, number, model, side):
            order.append((case['id'], side, number))
            return made_run('reached')
        rc, report, dirs = self.run_sides(one_run)
        ids = [c['id'] for c in report['cases']]
        self.assertEqual(len(ids), 2)
        self.assertEqual(order, [(i, s, n) for i in ids for s in ('without', 'with') for n in range(1, 11)])
        self.assertEqual(report['runs_per_case'], 10)
        for case in report['cases']:
            self.assertEqual([len(case[s]['runs']) for s in ('without', 'with')], [10, 10])
        self.assertEqual(dirs, [f'case-{n:03d}-{s}' for n in range(2) for s in ('with', 'without')])
        self.assertEqual(rc, 0)

    def test_the_report_records_each_cases_gap_and_the_gap_over_every_case(self):
        reached = {'without': 4, 'with': 9}

        def one_run(case, repo, dest, number, model, side):
            if side == 'without' and case['id'].endswith('divide-callers-keep-working') and number == 10:
                return made_run('unable')
            return made_run('reached' if number <= reached[side] else 'missed')
        rc, report, _ = self.run_sides(one_run)
        gaps = {c['id'].split('/')[-1]: c['gap'] for c in report['cases']}
        self.assertEqual(len(gaps), 2)
        for name, g in gaps.items():
            with self.subTest(case=name):
                if name == 'divide-callers-keep-working':
                    # 9/10 with, 4/9 without: the errored run left out, and marked.
                    self.assertAlmostEqual(g['value'], 0.9 - 4 / 9)
                    self.assertTrue(g['errors'])
                else:
                    self.assertAlmostEqual(g['value'], 0.9 - 0.4)
                    self.assertFalse(g['errors'])
        # Over every case: the mean of the two cases' gaps, each weighted
        # alike, not the summary's pooled rates, 18/20 with and 8/19 without.
        self.assertAlmostEqual(report['gap']['value'], ((0.9 - 0.4) + (0.9 - 4 / 9)) / 2)
        self.assertEqual((report['gap']['cases'], report['gap']['shared']), (2, 2))
        self.assertTrue(report['gap']['errors'])
        # A side with no run that didn't error has no rate, so no gap.
        rc, report, _ = self.run_sides(
            lambda case, repo, dest, number, model, side: made_run('unable' if side == 'with' else 'reached'),
            '--runs', '1', selection=OUTCOME_CASE)
        self.assertIsNone(report['cases'][0]['gap']['value'])
        self.assertIsNone(report['gap']['value'])
        self.assertTrue(report['gap']['errors'])

    def test_the_gap_is_the_mean_over_the_cases_both_sides_scored(self):
        # #140's fixture: ten runs a case a side; A scored on both sides, B
        # unable without the skill, C unable with it. Both sides scored 20 of
        # 30 runs, yet their pooled rates, 8/20 and 16/20, would give -40.
        def side(reached, scored):
            return {'runs': made_runs('reached', reached) + made_runs('missed', scored - reached)
                    + made_runs('unable', 10 - scored)}
        a = {'id': 'A', 'with': side(8, 10), 'without': side(6, 10)}
        b = {'id': 'B', 'with': side(0, 10), 'without': side(0, 0)}
        c = {'id': 'C', 'with': side(0, 0), 'without': side(10, 10)}
        rate = CompleteRate()
        cases = [a, b, c]
        summary = rate.summarize(cases)
        self.assertEqual([(summary[s]['reached'], summary[s]['runs'] - summary[s]['errors']) for s in ('with', 'without')],
                         [(8, 20), (16, 20)])
        g = rate.compare(cases)
        # Only A is shared: 8/10 - 6/10, +20 points, over 1 of 3 cases.
        self.assertAlmostEqual(g['value'], 0.2)
        self.assertEqual((g['cases'], g['shared'], g['errors']), (3, 1, True))
        self.assertAlmostEqual(a['gap']['value'], 0.2)
        for one in (b, c):
            self.assertIsNone(one['gap']['value'])
            self.assertEqual((one['gap']['cases'], one['gap']['shared']), (1, 0))
        # Without A no case is shared: no gap, where the pooled rule gave -100.
        g = rate.compare([b, c])
        self.assertIsNone(g['value'])
        self.assertEqual((g['cases'], g['shared']), (2, 0))
        # Each shared case weighs alike, however many of its runs scored:
        # +100 over 1 scored run and 0 over 10 average to +50.
        d = {'id': 'D', 'with': side(1, 1), 'without': side(0, 1)}
        e = {'id': 'E', 'with': side(5, 10), 'without': side(5, 10)}
        self.assertAlmostEqual(rate.compare([d, e])['value'], 0.5)

    def test_the_exit_status_reads_both_sides(self):
        for statuses, want in ((('reached', 'reached'), 0), (('reached', 'missed'), 1), (('missed', 'reached'), 1),
                               (('reached', 'unable'), 2), (('unable', 'missed'), 2), (('missed', 'unable'), 2)):
            with self.subTest(statuses=statuses):
                by_side = dict(zip(('without', 'with'), statuses))
                rc, report, _ = self.run_sides(
                    lambda case, repo, dest, number, model, side: made_run(by_side[side]),
                    '--runs', '1', selection=OUTCOME_CASE)
                self.assertEqual(rc, want)
                self.assertEqual(set(report['summary']), {'without', 'with'})
                for side in ('without', 'with'):
                    self.assertEqual(report['summary'][side]['errors'], int(by_side[side] == 'unable'))

    def test_an_interruption_leaves_a_run_interrupted_those_before_kept_and_the_rest_pending(self):
        def one_run(case, repo, dest, number, model, side):
            if side == 'with':
                raise KeyboardInterrupt
            return made_run('reached')
        rc, report, _ = self.run_sides(one_run, '--runs', '2')
        self.assertEqual(rc, runner.INTERRUPTED)
        self.assertTrue(report['interrupted'])
        first, *rest = report['cases']
        self.assertEqual([r['status'] for r in first['without']['runs']], ['reached', 'reached'])
        self.assertEqual([r['reason'] for r in first['with']['runs']], ['Interrupted by operator', 'Execution pending'])
        for case in rest:
            for side in ('without', 'with'):
                self.assertEqual({r['reason'] for r in case[side]['runs']}, {'Execution pending'})
        # bench.py records no row for a side never started.
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, 'report.json')
            path.write_text(json.dumps({**report, 'interrupted': False}))
            rows, _ = bench.read_report(path, 'complete-rate')
        self.assertEqual([(r[1], r[2]) for r in rows], [(first['id'].split('/')[1], 'without'),
                                                         (first['id'].split('/')[1], 'with')])
        self.assertEqual(rows[1][5], 2)

    def test_concurrency_counts_both_sides_runs_and_an_interruption_keeps_a_finished_one(self):
        import threading
        import time
        both = threading.Barrier(2, timeout=20)
        live, most, lock = [0], [0], threading.Lock()

        def one_run(case, repo, dest, number, model, side):
            with lock:
                live[0] += 1
                most[0] = max(most[0], live[0])
            try:
                if (case['id'], side) == (first, 'without'):
                    both.wait()  # a run of each of the case's sides at once, or the barrier breaks
                    return made_run('reached')
                if (case['id'], side) == (first, 'with'):
                    both.wait()
                    time.sleep(0.3)
                    raise KeyboardInterrupt
                time.sleep(0.05)
                return made_run('reached')
            finally:
                with lock:
                    live[0] -= 1
        first = CompleteRate().select(discover(REPO, 'skills/review-loop'))[0]['id']
        rc, report, _ = self.run_sides(one_run, '--runs', '1', '--concurrency', '2')
        self.assertEqual(rc, runner.INTERRUPTED)
        self.assertEqual(most[0], 2)
        case = report['cases'][0]
        self.assertEqual(case['id'], first)
        self.assertEqual(case['without']['runs'][0]['status'], 'reached')
        self.assertEqual(case['with']['runs'][0]['reason'], 'Interrupted by operator')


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
            self.assertEqual(bench.complete_row('probe', 'timeout', 'without', runs)[2:6], ('without', 3, 1, 1))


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
