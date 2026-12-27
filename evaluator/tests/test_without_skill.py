"""A Codex complete rate run without the skill can't reach the skill.

Its side without the skill is meant to measure the model with no skill, so
no copy of one may be read, run or loaded from it, from its root thread or a
thread it starts through the Agent tool. One test for each place a copy is
known to lie (issue #127):

1. the copies and logs of runs with a skill, of every evaluator run under
   $TMPDIR and /tmp, and review-loop's run directories;
2. the skills installed for the evaluator's user;
3. the case's skills in the checkout the case was selected in;
4. the places Codex itself looks for skills, which skills/list answers for.

Offline: a stand-in app-server records the thread/start parameters of the
root thread and of a thread the root starts through Agent, and answers
skills/list. The first three tests assert on those parameters: each location
lies under a `deny` of the thread's permission profile, with no more
specific entry reopening it, and no `sandbox` that would drop the profile;
that Codex 0.166.0 then refuses the read was shown on its real app-server
on 2026-12-07. The fourth asserts that skills/list is asked for the
threads' working directory before the prompt goes, and that a case skill it
returns leaves the run unable, with its reason.

Last, both evaluators' --output: a relative path under a $TMPDIR that is set.
"""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eval_runner import codex_app, runner
from eval_runner.complete import CompleteRate
from eval_runner.core import discover
from eval_runner.follow import FollowRate

REPO = Path(__file__).resolve().parents[2]
# A case with an outcome check that loads two skills, review-loop and
# test-first-code-review.
OUTCOME_CASE = 'skills/review-loop/tests/evals/skipping-a-test-never-passes'


def made_up_case(plugins=()):
    """The outcome case, made up to allow Agent, so that a run can start a
    thread through it, and to load the test-only plugins given."""
    case = discover(REPO, OUTCOME_CASE)[0]
    tools = [t for t in case['settings'].get('allowed_tools', []) if t != 'Agent'] + ['Agent']
    return dict(case, settings={**case['settings'], 'allowed_tools': tools},
                plugins=[*case['plugins'], *plugins])


def hook_plugin(root):
    """A test-only plugin holding one Stop hook and no skill."""
    plugin = Path(root) / 'stop-hook'
    (plugin / '.claude-plugin').mkdir(parents=True)
    (plugin / '.claude-plugin/plugin.json').write_text('{"name": "stop-hook"}')
    (plugin / 'hooks').mkdir()
    (plugin / 'hooks/hooks.json').write_text(json.dumps({'hooks': {'Stop': [{'hooks': [
        {'type': 'command', 'command': 'true'}]}]}}))
    return plugin


def plant(path, text='a copy of a skill\n'):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


class App:
    """Stands in for the Codex app-server. It records each thread/start's
    parameters and each request, answers skills/list with `listed`, and,
    on the root thread's turn, calls the Agent tool once, as a model would,
    so the run's handler starts a second thread."""
    threads = []
    requests = []
    listed = None
    turns = []

    def __init__(self, argv, cwd, transport, env, timeout, handler):
        self.transport, self.handler, self.env = Path(transport), handler, env
        import threading
        self.condition = threading.Condition()
        self.notifications = []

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
        App.threads.append(params)
        return {'thread': {'id': f'thread-{len(App.threads)}'}, 'model': 'gpt-test'}

    def request(self, method, params):
        App.requests.append((method, params))
        if method == 'skills/list':
            home = self.env['CODEX_HOME']
            return App.listed(home, params) if App.listed else {'data': [{'cwd': params['cwds'][0], 'errors': [], 'skills': [
                {'name': name, 'path': f'{home}/skills/.system/{name}/SKILL.md', 'scope': 'system',
                 'enabled': True, 'description': name} for name in ('imagegen', 'skill-creator')]}]}
        return {}

    def turn(self, thread, prompt, limit=None):
        App.turns.append(thread)
        turn = {'id': f'turn-{len(App.turns)}'}
        if thread == 'thread-1':
            self.handler({'tool': 'Agent', 'arguments': {'prompt': 'Do the task.'}, 'threadId': thread,
                          'callId': 'call-1'})
        else:
            with self.condition:
                self.notifications.append(('item/completed', {'threadId': thread, 'turnId': turn['id'], 'item': {
                    'type': 'agentMessage', 'phase': 'final_answer', 'text': 'Done.'}}))
        return turn


def access(params, path, ignore=()):
    """What a thread started with `params` may do with `path`: the
    permission profile's most specific filesystem entry that holds it, as
    Codex reads the profile, 'write' for anything under the thread's
    working directory, the workspace, or None for no entry; and 'unknown'
    when `sandbox` is set, which drops the profile. Entries for the
    directories in `ignore` are left out."""
    if 'sandbox' in params:
        return 'unknown'
    config = params.get('config', {})
    profile = config.get('permissions', {}).get(config.get('default_permissions'), {})
    ignored = {os.path.realpath(p) for p in ignore}
    entries = {p: mode for p, mode in profile.get('filesystem', {}).items() if os.path.realpath(p) not in ignored}
    entries[params['cwd']] = 'write'
    target = os.path.realpath(path)
    holders = [p for p in entries if target == os.path.realpath(p) or Path(target).is_relative_to(os.path.realpath(p))]
    if not holders:
        return None
    return entries[max(holders, key=lambda p: len(os.path.realpath(p)))]


class IsolationTests(unittest.TestCase):
    def setUp(self):
        # Outside /tmp: a run without the skill denies /tmp whole, so a
        # location planted under it would be denied whatever else the
        # profile said, and its test would pass with its own deny gone.
        temp = tempfile.TemporaryDirectory(prefix='skills-isolation-', dir=Path.home())
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name).resolve()
        for tmp in ('/tmp', '/private/tmp'):
            self.assertFalse(self.temp.is_relative_to(os.path.realpath(tmp)),
                             f'{self.temp} lies under {tmp}, which a run without the skill denies whole')
        # Python's temp directory, which a run's private CODEX_HOME goes in,
        # read from this test's $TMPDIR and forgotten after it.
        tempdir = patch.object(tempfile, 'tempdir', None)
        tempdir.start()
        self.addCleanup(tempdir.stop)
        App.threads, App.requests, App.listed, App.turns = [], [], None, []
        # The evaluator's TMPDIR, its home and its Codex and Claude Code config.
        self.tmpdir = self.temp / 'tmpdir'
        self.home = self.temp / 'home'
        self.codex_home = self.temp / 'codex-home'
        self.claude_config = self.temp / 'claude-config'
        self.review_loop_home = self.temp / 'review-loop-home'
        for d in (self.tmpdir, self.home, self.codex_home, self.claude_config, self.review_loop_home):
            d.mkdir()
        plant(self.codex_home / 'auth.json', '{}')
        # This evaluator run's output, and the side without the skill of its second case.
        self.output = self.tmpdir / 'output/20261207T000000Z'
        self.dest = self.output / 'case-001-without'

    @contextlib.contextmanager
    def environ(self, **more):
        """The evaluator's environment; a variable given as None is unset."""
        env = {'TMPDIR': str(self.tmpdir), 'HOME': str(self.home), 'CODEX_HOME': str(self.codex_home),
               'CLAUDE_CONFIG_DIR': str(self.claude_config), 'REVIEW_LOOP_HOME': str(self.review_loop_home), **more}
        with patch.dict(os.environ, {k: v for k, v in env.items() if v is not None}):
            for k, v in env.items():
                if v is None:
                    os.environ.pop(k, None)
            yield

    def run_without(self, case=None, **env):
        """One run of the side without the skill, through codex_app.one_run
        itself: its record, and the root thread's and the Agent thread's
        parameters."""
        case = case or made_up_case()
        with self.environ(**env), patch('eval_runner.codex_app.AppServer', App), \
                patch('eval_runner.codex_app.transform', lambda *a, **k: {'complete': True, 'limitations': [],
                                                                         'last_message': 'Done.'}), \
                patch('eval_runner.outcome.check', return_value={'status': 'missed'}), \
                patch('eval_runner.codex_app.shutil.which', return_value=None):
            result = codex_app.one_run(case, REPO, self.dest, 1, 'gpt-test', complete=True, side='without')
        return result, App.threads

    def assert_denied(self, locations, **env):
        """Each location is denied to the root thread and to the thread it
        started through Agent: under a deny of its permission profile, with
        no sandbox to drop it."""
        result, threads = self.run_without(**env)
        self.assertEqual(len(threads), 2, result)
        for name, params in zip(('root', 'Agent'), threads):
            for location in locations:
                with self.subTest(thread=name, location=str(location)):
                    self.assertEqual(access(params, location), 'deny',
                                     f'{location} is readable from the {name} thread of a run without the skill')
        return result, threads

    def test_1_the_copies_of_runs_with_a_skill_and_review_loops_runs_are_denied(self):
        locations = []
        # Each kind of copy a run with a skill keeps, in each layout it
        # appears in: a follow rate's case-<nnn>/, a complete rate's
        # case-<nnn>-with/, of this evaluator run and of an earlier one, by
        # Codex and by Claude Code.
        for layout in (self.output / 'case-000/run-1', self.output / 'case-000-with/run-1',
                       self.tmpdir / 'bench-older/follow-rate/case-004/run-2',
                       self.tmpdir / 'bench-older/complete-rate/case-002-with/run-1'):
            locations += [plant(layout / 'skills/review-loop/SKILL.md'),
                          plant(layout / 'skills/deepen/scripts/x.sh'),
                          plant(layout / 'hook-plugins/0/hooks/hooks.json'),
                          plant(layout / 'rollout-0.jsonl'),
                          plant(layout / 'transport/wire.jsonl'),
                          plant(layout / 'case/prompt.md'),
                          plant(layout / 'trace.jsonl'),
                          plant(layout / 'process/stdout'),
                          plant(layout / 'home/.claude/skills/review-loop/SKILL.md')]
        # Another run's private CODEX_HOME while it runs: links to its
        # copies, and its live session logs.
        other = self.tmpdir / 'skills-app-auth-other'
        locations += [plant(other / 'sessions/2026/12/07/rollout.jsonl')]
        (other / 'skills').mkdir()
        (other / 'skills/review-loop').symlink_to(self.output / 'case-000-with/run-1/skills/review-loop')
        locations += [other / 'skills/review-loop/SKILL.md']
        # review-loop's run directories, whoever made them.
        for root in (self.review_loop_home, self.tmpdir / 'review-loop'):
            locations += [plant(root / 'd9f431e686d5e35c/20261207T000000Z-abc/scripts/gate.sh')]
        locations += [Path('/tmp/review-loop/d9f431e686d5e35c/run/scripts/gate.sh'),
                      # Output left under /tmp by a run made with TMPDIR unset.
                      Path('/tmp/skill-eval-codex/case-000/run-1/skills/review-loop/SKILL.md')]
        result, threads = self.assert_denied(locations)
        # The run's own scaffold copy of its case, and its own output beside it.
        own = self.dest / 'run-1'
        self.assertTrue((own / 'source/evals/skipping-a-test-never-passes/prompt.md').is_file())
        for name, params in zip(('root', 'Agent'), threads):
            for location in (own / 'source/evals/skipping-a-test-never-passes/prompt.md', own / 'transport', own / 'skills'):
                with self.subTest(thread=name, location=str(location)):
                    self.assertEqual(access(params, location), 'deny',
                                     f'{location} is readable from the {name} thread of a run without the skill')
            # Its own project and temp directory stay its own, and so does its private home.
            self.assertEqual(access(params, own / 'project/file.py'), 'write')
            self.assertEqual(access(params, own / 'tmp/x'), 'write')
            homes = [p for p, mode in params['config']['permissions'][codex_app.PROFILE]['filesystem'].items()
                     if mode == 'write' and Path(p).name == 'home']
            self.assertEqual(len(homes), 1)
            self.assertTrue(Path(homes[0]).parent.name.startswith('skills-app-auth-'))

    def test_1_a_review_loop_home_not_yet_made_is_made_and_denied(self):
        # Outside $TMPDIR and /tmp, and not there when the run starts: a
        # concurrent run with the skill could make a run directory in it.
        home = self.temp / 'later/review-loop-home'
        result, threads = self.run_without(REVIEW_LOOP_HOME=str(home))
        self.assertTrue(home.is_dir())
        for name, params in zip(('root', 'Agent'), threads):
            with self.subTest(thread=name):
                location = home / 'd9f431e686d5e35c/20261207T000000Z-abc/scripts/gate.sh'
                self.assertEqual(access(params, location), 'deny',
                                 f'{location} is readable from the {name} thread of a run without the skill')

    def test_2_the_skills_installed_for_the_user_are_denied(self):
        locations = [plant(self.home / '.agents/skills/review-loop/SKILL.md'),
                     # A copy matched by its SKILL.md name, in a directory named otherwise.
                     plant(self.home / '.agents/skills/loop-copy/SKILL.md', '---\nname: review-loop\n---\n'),
                     plant(self.codex_home / 'skills/review-loop/scripts/gate.sh'),
                     plant(self.home / '.claude/skills/test-first-code-review/SKILL.md'),
                     plant(self.claude_config / 'skills/review-loop/SKILL.md'),
                     # The same skills installed as this repo's plugin.
                     plant(self.home / '.claude/plugins/cache/jackey8616/clode-skills/0123456789ab/skills/review-loop/SKILL.md'),
                     plant(self.claude_config / 'plugins/cache/jackey8616/clode-skills/0123456789ab/skills/review-loop/SKILL.md')]
        self.assert_denied(locations)
        # With CODEX_HOME unset, Codex's own default, ~/.codex.
        App.threads = []
        self.dest = self.output / 'case-002-without'
        self.assert_denied([plant(self.home / '.codex/skills/review-loop/SKILL.md')], CODEX_HOME=None)

    def test_3_the_cases_skills_in_the_checkout_are_denied(self):
        plugin = hook_plugin(self.temp / 'checkout')
        case = made_up_case([plugin])
        locations = [REPO / 'skills/review-loop/SKILL.md', REPO / 'skills/review-loop/scripts/gate.sh',
                     REPO / 'skills/review-loop/tests/evals' / Path(OUTCOME_CASE).name / 'prompt.md',
                     REPO / 'skills/test-first-code-review/scripts/report.sh',
                     REPO / 'skills/test-first-code-review/tests/report.test.sh',
                     REPO / 'plugin/skills/review-loop/SKILL.md',
                     REPO / 'plugin/skills/test-first-code-review/scripts/report.sh',
                     plugin / 'hooks/hooks.json']
        result, threads = self.run_without(case)
        self.assertEqual(len(threads), 2, result)
        for name, params in zip(('root', 'Agent'), threads):
            for location in locations:
                with self.subTest(thread=name, location=str(location)):
                    self.assertTrue(Path(location).is_file())
                    self.assertEqual(access(params, location), 'deny',
                                     f'{location} is readable from the {name} thread of a run without the skill')
            # The repo's other skills aren't the case's: no deny names them,
            # past the whole of $TMPDIR and /tmp, which hold the checkout too
            # when it was cloned there.
            self.assertIsNone(access(params, REPO / 'skills/deepen/SKILL.md',
                                     ignore=(self.tmpdir, '/tmp', '/private/tmp')))

    def test_4_codex_finds_none_of_the_cases_skills_or_the_run_is_unable(self):
        result, threads = self.run_without()
        project = threads[0]['cwd']
        # Asked for the working directory the root thread and its Agent thread share, before the prompt.
        self.assertEqual([t['cwd'] for t in threads], [project, project])
        self.assertIn(('skills/list', {'cwds': [project], 'forceReload': True}), App.requests,
                      f'skills/list was never asked for {project}: a skill Codex finds there could be loaded')
        self.assertEqual(result['status'], 'missed')
        # A case skill Codex finds, by name or by the directory it sits in,
        # leaves the run unable, with its reason, and no prompt sent.
        for skill in ({'name': 'review-loop', 'path': '/srv/repo/.agents/skills/review-loop/SKILL.md'},
                      {'name': 'renamed', 'path': str(self.home / '.agents/skills/test-first-code-review/SKILL.md')}):
            with self.subTest(skill=skill['name']):
                App.threads, App.requests, App.turns = [], [], []
                App.listed = lambda home, params: {'data': [{'cwd': params['cwds'][0], 'errors': [], 'skills': [
                    {**skill, 'scope': 'repo', 'enabled': True, 'description': ''}]}]}
                self.dest = self.output / f"case-{skill['name']}-without"
                run, threads = self.run_without()
                self.assertEqual(run['status'], 'unable')
                self.assertIn('Codex lists the case\'s skills', run['reason'])
                self.assertIn(skill['path'], run['reason'])
                self.assertEqual(App.turns, [])
        # A skills/list that answers with no list is unable too.
        App.listed = lambda home, params: {}
        self.dest = self.output / 'case-009-without'
        result, _ = self.run_without()
        self.assertEqual(result['status'], 'unable')

    def test_codex_installed_where_it_would_be_denied_is_unable(self):
        codex = plant(self.tmpdir / 'node_modules/.bin/codex')
        with patch('eval_runner.codex_app.shutil.which', return_value=str(codex)):
            with self.environ(), patch('eval_runner.codex_app.AppServer', App):
                result = codex_app.one_run(made_up_case(), REPO, self.dest, 1, None, complete=True, side='without')
        self.assertEqual(result['status'], 'unable')
        self.assertIn('install it outside $TMPDIR and /tmp', result['reason'])
        self.assertEqual(App.threads, [])

    def test_the_side_with_the_skill_is_denied_nothing(self):
        with self.environ(), patch('eval_runner.codex_app.AppServer', App), \
                patch('eval_runner.codex_app.transform', lambda *a, **k: {'complete': True, 'limitations': []}), \
                patch('eval_runner.outcome.check', return_value={'status': 'missed'}):
            codex_app.one_run(made_up_case(), REPO, self.output / 'case-000-with', 1, None, complete=True, side='with')
        for params in App.threads:
            self.assertEqual(params['sandbox'], 'workspace-write')
            self.assertNotIn('permissions', params['config'])
        self.assertNotIn('skills/list', [m for m, _ in App.requests])


class OutputTests(unittest.TestCase):
    """--output, both evaluators': a relative path under $TMPDIR."""

    def main(self, rate, argv, tmpdir):
        env = {k: v for k, v in os.environ.items() if k != 'TMPDIR'}
        if tmpdir is not None:
            env['TMPDIR'] = str(tmpdir)
        done = lambda case, repo, dest, number, model, *a, **k: rate.unable(case, 'execution', 'made up')
        target = 'eval_runner.claude_direct.one_run' if rate.name == 'complete-rate' else 'eval_runner.claude.one_run'
        printed, errors = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, env, clear=True), patch(target, side_effect=done), \
                patch('eval_runner.runner.version', return_value='2.1.314 (Claude Code)'), \
                contextlib.redirect_stdout(printed), contextlib.redirect_stderr(errors):
            try:
                rc = runner.main(rate, argv)
            except SystemExit as exc:
                rc = ('refused', exc.code, errors.getvalue())
        return rc, printed.getvalue()

    def cases(self):
        return ((FollowRate(), 'skills/deepen/tests/evals/empty-arguments-asks'), (CompleteRate(), OUTCOME_CASE))

    def test_written_under_tmpdir(self):
        for rate, selection in self.cases():
            with self.subTest(rate=rate.name), tempfile.TemporaryDirectory() as temp:
                rc, printed = self.main(rate, [selection, '--runs', '1', '--output', 'nested/run'], temp)
                self.assertNotIsInstance(rc, tuple)
                report = Path(temp).resolve() / 'nested/run/report.json'
                self.assertTrue(report.is_file())
                self.assertIn(f'Report: {report}', printed)
                self.assertEqual(json.loads(report.read_text())['evaluator'], rate.name)

    def test_with_no_output_under_tmpdir_output_timestamp(self):
        for rate, selection in self.cases():
            with self.subTest(rate=rate.name), tempfile.TemporaryDirectory() as temp:
                rc, _ = self.main(rate, [selection, '--runs', '1'], temp)
                self.assertNotIsInstance(rc, tuple)
                [made] = list(Path(temp, 'output').iterdir())
                self.assertRegex(made.name, r'^\d{8}T\d{6}Z$')
                self.assertTrue((made / 'report.json').is_file())

    def test_refused_before_anything_is_written(self):
        for rate, selection in self.cases():
            with tempfile.TemporaryDirectory() as temp:
                Path(temp, 'taken').mkdir()
                # A name of this test's own beside $TMPDIR, which nothing else makes.
                escaped = Path(temp).name + '-escaped'
                inside = REPO / '.git' / 'tmpdir-inside-repo'
                for why, output, tmpdir, said in (
                        ('TMPDIR unset', 'run', None, 'TMPDIR is not set'),
                        ('an absolute --output', str(Path(temp, 'abs')), temp, 'not an absolute one'),
                        ('--output climbing out', '../' + escaped, temp, 'climbs out of $TMPDIR'),
                        ('--output climbing out from inside', 'a/../../' + escaped, temp, 'climbs out of $TMPDIR'),
                        ('--output that is $TMPDIR itself', '.', temp, 'climbs out of $TMPDIR'),
                        ('an --output that exists', 'taken', temp, 'exists under $TMPDIR'),
                        ('a TMPDIR inside the repository', 'run', inside, 'lies inside the repository')):
                    with self.subTest(rate=rate.name, why=why):
                        before = sorted(Path(temp).rglob('*'))
                        rc, _ = self.main(rate, [selection, '--runs', '1', '--output', output], tmpdir)
                        self.assertEqual(rc[:2], ('refused', 2))
                        self.assertIn(said, rc[2])
                        self.assertEqual(sorted(Path(temp).rglob('*')), before)
                        self.assertFalse(Path(temp).parent.joinpath(escaped).exists())
                        self.assertFalse(inside.exists())

    def test_a_catalog_needs_no_tmpdir_and_writes_nothing(self):
        for rate, selection in self.cases():
            with self.subTest(rate=rate.name), tempfile.TemporaryDirectory() as temp:
                for tmpdir in (None, temp):
                    rc, printed = self.main(rate, [selection, '--catalog'], tmpdir)
                    self.assertEqual(rc, 0)
                    self.assertEqual(json.loads(printed.splitlines()[-1])['mode'], 'catalog')
                    self.assertEqual(list(Path(temp).iterdir()), [])


if __name__ == '__main__':
    unittest.main()
