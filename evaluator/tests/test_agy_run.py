"""Both rates' Antigravity CLI runs, through a stand-in agy (agy_stand_in.py):
how every process is started, what makes a run unable, the turn limit, the
Stop hook, what a run without the skill is closed to, and the judge. Offline:
every run here is made up."""
import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agy_stand_in import MODEL, Agy, answer, command, tool
from eval_runner import agy_cli, agy_hook, agy_run, runner
from eval_runner.complete import CompleteRate
from eval_runner.core import discover
from eval_runner.follow import FollowRate
from eval_runner.judge import AgyJudge, profile
from eval_runner.judge import grade as judge_grade
from eval_runner.pins import AGY_JUDGE_MODEL

REPO = Path(__file__).resolve().parents[2]
PLAIN_CASE = 'skills/deepen/tests/evals/empty-arguments-asks'
# A case with an outcome check, which loads two skills.
OUTCOME_CASE = 'skills/review-loop/tests/evals/skipping-a-test-never-passes'
HOOK_CASE = 'skills/review-loop/tests/evals/stop-hook-asks-to-commit'
OTHER_MODEL = 'gemini-4-hydrogen-medium'

FILES = {
    'SKILL.md': '---\nname: demo\ndescription: A made-up skill.\n---\nWrite done.txt.\n',
    'agents/openai.yaml': 'interface:\n  display_name: Demo\n',
    'tests/README.md': 'Not installed.\n',
    'tests/evals/one/case.yaml': 'context:\n  scaffold_script: place-files.sh\n',
    'tests/evals/one/prompt.md': '---\nmax_turns: 3\nallowed_tools: [Bash, Write, Agent]\n---\n/demo Write it.\n',
    'tests/evals/one/baseline-prompt.md': 'Write done.txt.\n',
    'tests/evals/one/place-files.sh': 'git init -q .\necho start > start.txt\n',
    'tests/evals/one/post-check.sh': '[ -f done.txt ] && echo "ok   done.txt is there" || { echo "FAIL no done.txt"; exit 1; }\n',
    'tests/evals/one/graders/01-writes.md': '---\ntype: tool_used\ntool: Write\nmin: 1\n---\nIt writes.\n',
    'tests/evals/one/graders/02-says-done.md': '---\ntype: regex\ntarget: last_message\npattern: Done\n---\nIt says so.\n',
    'tests/evals/one/graders/03-no-edit.md': '---\ntype: tool_used\ntool: Edit\nmin: 0\nmax: 0\n---\nNo edit.\n',
}
WRITE = tool('write_file', Path='{project}/done.txt', Content='done\n', Overwrite=True)
LOOK = {'tools': [command('ls')]}
DONE = {'text': 'Done.'}


def why(run):
    """Why a run is unable: the run's own reason, or its graders'."""
    return run['reason'] or run['judgments'][0]['reason']


class AgyCase(unittest.TestCase):
    def setUp(self):
        self.agy = Agy(self)
        # A made-up repo with one skill and one case, outside every place a
        # run without the skill is closed to.
        self.repo = self.agy.temp / 'repo'
        self.skill = self.repo / 'skills/demo'
        for name, text in FILES.items():
            (self.skill / name).parent.mkdir(parents=True, exist_ok=True)
            (self.skill / name).write_text(text)
        self.output = self.agy.tmpdir / 'output/case-000'

    def case(self, **settings):
        case = discover(self.repo, 'skills')[0]
        return dict(case, settings={**case['settings'], **settings})

    def run_case(self, calls=None, case=None, side=None, number=1, env=None, **script):
        """One run through agy_run.one_run itself: the follow rate's, or the
        complete rate's on `side`."""
        if calls is not None or script:
            self.agy.scenario['run'] = {'calls': calls or [{'tools': [WRITE]}, DONE], **script}
        output = self.output.with_name(f'{self.output.name}-{side}') if side else self.output
        with self.agy.installed(**(env or {})):
            return agy_run.one_run(case or self.case(), self.repo, output, number, MODEL, complete=bool(side), side=side)

    def root(self, side=None, number=1):
        return self.output.with_name(f'{self.output.name}-{side}' if side else self.output.name) / f'run-{number}'

    def both(self, calls=None, **more):
        """The same scripted run in the follow rate and in the complete
        rate's two sides."""
        return {side: self.run_case(calls, side=side, **more) for side in (None, 'with', 'without')}

    def again(self):
        """A fresh output for the next runs of one test."""
        self.output = self.output.with_name(f'case-{int(self.output.name[5:8]) + 1:03d}')


class RunTests(AgyCase):
    def test_a_follow_rate_run_is_graded(self):
        run = self.run_case([{'tools': [WRITE]}, DONE])
        self.assertEqual((run['status'], run['score']), ('passed', 1.0), run)
        self.assertEqual(run['execution_model'], MODEL)
        self.assertEqual(run['usage'], {'input_tokens': 280, 'cached_input_tokens': 80, 'output_tokens': 14})
        self.assertEqual(run['turn_limit'], {'max_turns': 3, 'root_model_calls': 2, 'stopped': False})
        self.assertEqual((run['model_turns'], run['root_model_turns'], run['runtime']), (2, 2, 'agy -p'))
        [call] = self.agy.calls('run')
        self.assertEqual(call['argv'][:2], ['-p', '/demo Write it.'])
        self.assertEqual(call['argv'][call['argv'].index('--model') + 1], MODEL)
        self.assertIn('--sandbox', call['argv'])
        # Its files, where the other vendors' are, and no HOME beside them.
        root = self.root()
        self.assertEqual((root / 'project/done.txt').read_text(), 'done\n')
        self.assertTrue(list((root / 'transcripts').iterdir()))
        self.assertFalse((root / 'home').exists())
        self.assertEqual(json.loads((root / 'evidence.json').read_text())['created_files'], 'done.txt')

    def test_commands_see_the_installed_skills_and_ast_grep(self):
        # The sandbox shows commands nothing of the user's home, where a run's
        # HOME, so its skill's scripts, and README's ast-grep lie. Both are
        # opened for reading alone, ast-grep on both sides alike.
        program = plant(self.agy.user / '.ast-grep/lib/ast-grep', '#!/bin/sh\n')
        program.chmod(0o755)
        link = self.agy.user / '.ast-grep/path/ast-grep'
        link.parent.mkdir()
        link.symlink_to(program)
        tools = [f'read_file({path})' for path in sorted({str(link), os.path.realpath(link)})]
        # No other ast-grep of the machine's.
        path = os.pathsep.join([str(link.parent), *(p for p in os.environ['PATH'].split(os.pathsep)
                                                    if not os.path.exists(os.path.join(p, 'ast-grep')))])
        for side in (None, 'with', 'without'):
            with self.subTest(side=side), patch.dict(os.environ, {'PATH': path}):
                self.run_case(side=side)
                [call] = self.agy.calls('run')[-1:]
                skills = [] if side == 'without' else [f"read_file({call['home']}/.agents/skills)"]
                self.assertEqual(settings_of(call)['permissions']['allow'], skills + tools)

    def test_a_failed_grader_is_a_valid_result(self):
        run = self.run_case([DONE])
        self.assertEqual(run['status'], 'failed')
        self.assertEqual([g['passed'] for g in run['judgments']], [False, True, True])

    def test_the_complete_rates_two_sides(self):
        for side, prompt in (('with', '/demo Write it.'), ('without', 'Write done.txt.')):
            with self.subTest(side=side):
                self.assertEqual(self.run_case([{'tools': [WRITE]}, DONE], side=side)['status'], 'reached')
                call = self.agy.calls('run')[-1]
                self.assertEqual(call['argv'][1], prompt)
                installed = {f for f in call['home_files'] if f.startswith('.agents/')}
                # As install.sh installs it, its tests left out.
                self.assertEqual(installed, {'.agents/skills/demo/SKILL.md', '.agents/skills/demo/agents/openai.yaml'}
                                 if side == 'with' else set())
                self.again()
                self.assertEqual(self.run_case([DONE], side=side)['status'], 'missed')

    def test_agys_exit_code_does_not_decide(self):
        for side, run in self.both([{'tools': [WRITE]}, DONE], exit=7).items():
            self.assertEqual(run['status'], 'reached' if side else 'passed', run)

    def test_every_process_has_a_private_home_and_auto_update_off(self):
        self.agy.scenario['votes'] = ['PASS'] * 3
        (self.skill / 'tests/evals/one/graders/04-judged.md').write_text(
            '---\ntype: llm\nfocus: last_message\n---\nIt says it is done.\n')
        for secret in ('.gemini/skills/mine/SKILL.md', '.gemini/config/hooks.json', '.agents/skills/mine/SKILL.md'):
            (self.agy.user / secret).parent.mkdir(parents=True, exist_ok=True)
            (self.agy.user / secret).write_text('the user\'s own')
        before = sorted(self.agy.user.rglob('*'))
        with patch.dict(os.environ, {'AGY_CLI_DISABLE_AUTO_UPDATE': 'false', 'AGY_MODEL': 'x', 'GEMINI_API_KEY': 'k',
                                     'GOOGLE_GEMINI_BASE_URL': 'http://elsewhere'}):
            for side in (None, 'with', 'without'):
                self.assertNotEqual(self.run_case(side=side)['status'], 'unable')
            with self.agy.installed():
                self.assertEqual(agy_cli.version(), '1.5.30')
                self.assertTrue(agy_cli.signed_in())
        calls = self.agy.calls()
        self.assertEqual([len(self.agy.calls(kind)) for kind in ('run', 'judge')], [3, 3])
        self.assertIn(['--version'], [c['argv'] for c in calls])
        self.assertIn(['login', '--status'], [c['argv'] for c in calls])
        homes = [c['home'] for c in calls if '-p' in c['argv']]
        self.assertEqual(len(set(homes)), len(homes), 'A run or a vote shares its HOME')
        for call in calls:
            with self.subTest(argv=call['argv'][:2]):
                self.assertNotEqual(Path(call['home']), self.agy.user)
                self.assertFalse(Path(call['home']).exists(), 'A private HOME is left behind')
                self.assertEqual(call['env']['AGY_CLI_DISABLE_AUTO_UPDATE'], 'true')
                self.assertFalse({'AGY_MODEL', 'GEMINI_API_KEY', 'GOOGLE_GEMINI_BASE_URL'} & set(call['env']))
                # Signed in through a link to the keychains and an empty
                # session file: nothing of the user's is copied.
                self.assertEqual(call['keychains'], str(self.agy.user / 'Library/Keychains'))
                self.assertEqual(call['home_files']['.gemini/antigravity-unified-session'], '')
                self.assertNotIn('the user\'s own', json.dumps(call['home_files']))
                self.assertEqual(set(json.loads(call['home_files']['.gemini/config/skills.json'])['exclude']),
                                 set(agy_cli.BUILTIN_SKILLS))
                self.assertEqual(call['stdin'], '')
        self.assertEqual(sorted(self.agy.user.rglob('*')), before)
        self.assertTrue((self.agy.user / 'Library/Keychains/login.keychain-db').is_file())

    def test_no_execution_agent_has_web_search(self):
        def agents(call):
            plugin = '.gemini/config/plugins/bench/agents/'
            found = {f[len(plugin):-3]: text for f, text in call['home_files'].items() if f.startswith(plugin)}
            return {name: set(text.split('tools: [')[1].split(']')[0].split(', ')) for name, text in found.items()}, found
        basic = {'read_file', 'edit_file', 'write_file', 'run_command'}
        texts = []
        for side in ('with', 'without'):
            self.run_case(side=side)
            call = self.agy.calls('run')[-1]
            tools, text = agents(call)
            self.assertEqual(tools, {'bench': basic | {'invoke_subagent', 'send_message'}, 'bench-sub': basic | {'send_message'}})
            self.assertEqual(call['argv'][call['argv'].index('--agent') + 1], 'bench')
            texts.append(text)
        self.assertEqual(*texts)
        # A case that doesn't allow Agent gets no agent to start.
        self.run_case(case=self.case(allowed_tools=['Bash']))
        self.assertEqual(agents(self.agy.calls('run')[-1])[0], {'bench': basic})

    def test_no_other_subagent_and_no_web_search_gets_through(self):
        # agy lets a custom agent name any subagent, its own `research`, which
        # searches the web, among them.
        search = {'tools': [tool('search_web', query='the answer')]}
        own = {**tool('invoke_subagent', Prompt='Look it up.', Role='Researcher', TypeName='research'),
               'child': [search, {'tools': [answer('Found it.')]}, {'text': 'Sent.'}]}
        ours = {**tool('invoke_subagent', Prompt='Help.', Role='Helper', TypeName='bench-sub'),
                'child': [{'tools': [answer('Helped.')]}, {'text': 'Sent.'}]}
        runs = self.both([{'tools': [own]}, {'tools': [ours, WRITE]}, {'text': 'Waiting.'}, DONE],
                         case=self.case(max_turns=5))
        self.assertEqual({side: run['status'] for side, run in runs.items()},
                         {None: 'passed', 'with': 'reached', 'without': 'reached'}, runs)
        for side in runs:
            with self.subTest(side=side):
                # The refused start is a call with its error; no conversation
                # came of it, and the run's own subagent worked.
                evidence = json.loads((self.root(side) / 'evidence.json').read_text())
                self.assertEqual([(c['name'], c['status']) for c in evidence['calls']],
                                 [('Agent', 'ERROR'), ('Agent', 'DONE'), ('Write', 'DONE')])
                self.assertIn('This run has one subagent to start', json.dumps(evidence['trace']))
                self.assertNotIn('search_web', json.dumps(evidence['calls']))
                self.assertEqual(len(list((self.root(side) / 'transcripts').iterdir())), 2)
                self.assertNotIn('PreToolUse', [r['event'] for r in evidence['stops']])
                log = [json.loads(line) for line in (self.root(side) / 'hook.jsonl').read_text().splitlines()]
                self.assertEqual([(r['payload']['toolCall']['args']['TypeName'], bool(r['refused']))
                                  for r in log if r['event'] == 'PreToolUse'], [('research', True), ('bench-sub', False)])
        # A search itself, by the root or by the run's own child.
        self.again()
        for calls in ([search, DONE], [{'tools': [{**ours, 'child': [search, *ours['child']]}]}, {'text': 'Waiting.'}, DONE]):
            self.run_case(calls)
            steps = [json.loads(line) for path in (self.root() / 'transcripts').iterdir()
                     for line in path.read_text().splitlines()]
            at = next(i for i, s in enumerate(steps) if 'search_web' in json.dumps(s.get('tool_calls')))
            self.assertEqual((steps[at + 1]['status'], steps[at + 1].get('error')), ('ERROR', 'This run has no web search.'))
            self.again()

    def test_a_call_the_hook_cannot_read_is_refused(self):
        config = {'log': str(Path(self.agy.temp) / 'hook.jsonl'), 'subagent': 'bench-sub'}
        ok = {'name': 'invoke_subagent', 'args': {'TypeName': 'bench-sub'}}
        for call, denied in (
                (ok, False), ({'name': 'invoke_subagent', 'args': {'Subagents': [ok['args'], ok['args']]}}, False),
                ({'name': 'invoke_subagent', 'args': {'Subagents': [ok['args'], {'TypeName': 'self'}]}}, True),
                ({'name': 'invoke_subagent', 'args': {'Subagents': []}}, True),
                ({'name': 'invoke_subagent', 'args': {}}, True), ({'name': 'invoke_subagent', 'args': None}, True), (None, True)):
            with self.subTest(call=call):
                answer = agy_hook.before_tool(config, {'toolCall': call, 'conversationId': 'a', 'rootConversationId': 'a'})
                self.assertEqual(answer.get('decision'), 'deny' if denied else None)
                self.assertEqual(bool(answer.get('reason')), denied)

    def test_a_child_and_its_skill_are_in_the_evidence(self):
        read = tool('read_file', Path='{home}/.agents/skills/demo/SKILL.md')
        start = {**tool('invoke_subagent', Prompt='/demo', Role='Worker', TypeName='bench-sub'),
                 'child': [{'tools': [read]}, {'tools': [answer('It is written.')]}, {'text': 'Sent.'}]}
        run = self.run_case([{'tools': [start]}, {'text': 'Waiting.'}, DONE])
        evidence = json.loads((self.root() / 'evidence.json').read_text())
        self.assertTrue(evidence['complete'], evidence['limitations'])
        self.assertEqual([(c['name'], c['input'].get('skill')) for c in evidence['calls']], [('Agent', None), ('Skill', 'demo')])
        # The child's three calls, beside the root's three, are its tokens.
        self.assertEqual((run['model_turns'], run['root_model_turns']), (6, 3))
        self.assertEqual(run['usage']['input_tokens'], 6 * 140)

    def test_a_skill_read_by_a_path_from_the_project(self):
        read = [tool('read_file', Path=path) for path in ('../home/.agents/skills/demo/SKILL.md', 'start.txt')]
        self.run_case([{'tools': read}, DONE])
        evidence = json.loads((self.root() / 'evidence.json').read_text())
        self.assertEqual([c['name'] for c in evidence['calls']], ['Skill', 'Read'])

    def test_a_skills_text_by_another_path_leaves_the_evidence_incomplete(self):
        (self.agy.temp / 'alias').symlink_to(self.root())
        installed = '"$HOME/.agents/skills/demo/SKILL.md"'
        link, read = command(f'ln -s {installed} it.md'), tool('read_file', Path='it.md')
        for how, tools in {
                "the operator's own link": [tool('read_file', Path=f"{self.agy.temp / 'alias'}/home/.agents/skills/demo/SKILL.md")],
                'a link': [link, read], 'a link since removed': [link, read, command('rm it.md')],
                'a link since a longer copy': [link, read, command(f'rm it.md; (cat {installed}; echo note) > it.md')],
                'a link since a pipe': [link, read, command('rm it.md; mkfifo it.md')],
                'a copy': [command(f'cp {installed} it.md'), read]}.items():
            with self.subTest(how=how):
                run = self.run_case([{'tools': [WRITE, *tools]}, DONE])
                self.assertEqual((run['status'], why(run)),
                                 ('unable', 'A skill\'s SKILL.md was read by another path than its own'))
                self.again()
        # Another file is a Read, with a line of the skill's or not.
        line = (self.skill / 'SKILL.md').read_text().splitlines()[0]
        for text in ('', line, line + '\nMore.'):
            run = self.run_case([{'tools': [WRITE, command(f"printf -- '{text}' > it.md"), read, command('rm it.md')]}, DONE])
            self.assertEqual(run['status'], 'passed', run)
            self.again()


class UnableTests(AgyCase):
    def test_a_run_that_got_past_its_own_tools_is_unable_in_both_rates(self):
        # agy makes the call when a hook of its fails.
        search = {'tools': [tool('search_web', query='the answer')]}
        start = {**tool('invoke_subagent', Prompt='Look it up.', Role='Researcher', TypeName='research'),
                 'child': [{'tools': [answer('Found it.')]}, {'text': 'Sent.'}]}
        ours = {**start, 'args': {**start['args'], 'TypeName': 'bench-sub'}, 'child': [search, *start['child']]}
        with patch.object(agy_run, 'PRE_TOOL', 'nothing'):
            for calls, name in (([search], 'search_web'), ([{'tools': [start]}, {'text': 'Waiting.'}], 'invoke_subagent'),
                                ([{'tools': [ours]}, {'text': 'Waiting.'}], 'search_web')):
                self.assert_unable_in_both('another subagent: ' + name, [*calls, {'tools': [WRITE]}, DONE])

    def assert_unable_in_both(self, said, calls=None, **more):
        for side, run in self.both(calls, **more).items():
            with self.subTest(side=side or 'follow', said=said):
                self.assertEqual(run['status'], 'unable', run)
                self.assertIn(said, why(run))
                self.assertIsNone(run.get('score'))
        self.again()

    def test_what_makes_a_run_unable_in_both_rates(self):
        self.assert_unable_in_both('Timed out after 1 seconds', sleep=5, case=self.case(timeout_seconds=1))
        self.assert_unable_in_both('started no conversation', nothing=True)
        self.assert_unable_in_both('without reporting an end', endless=True)
        self.assert_unable_in_both('built-in skills its exclude list does not name: brand_new', builtin=['theme', 'brand_new'])
        # The server's, or the quota's, end: in the result, or only in agy's
        # last stop and the transcript.
        self.assert_unable_in_both('ERROR: quota exceeded', status='ERROR', error='quota exceeded', exit=3)
        ended = {'fails': 'API error (attempt 9): No capacity'}
        self.assert_unable_in_both('No capacity', [{'tools': [WRITE]}, ended])
        self.assert_unable_in_both('No capacity', [{'tools': [WRITE]}, {**ended, 'unseen': True}])
        (self.skill / 'tests/evals/one/place-files.sh').write_text('exit 1\n')
        started = len(self.agy.calls('run'))
        self.assert_unable_in_both('Scaffold failed')
        self.assertEqual(len(self.agy.calls('run')), started, 'agy was started after a failed scaffold')

    def test_a_skill_the_root_prompt_names_not_expanded(self):
        for side in (None, 'with'):
            run = self.run_case([{'tools': [WRITE]}, DONE], side=side, unexpanded=True)
            self.assertEqual(run['status'], 'unable')
            self.assertIn('did not expand the prompt\'s /demo', why(run))
        self.again()
        # As much another of the case's skills, when the prompt starts with it.
        plant(self.repo / 'skills/two/SKILL.md').write_text('---\nname: two\ndescription: Another.\n---\nHelp.\n')
        case = dict(self.case(), prompt='/two Write it.\n', plugins=[self.repo / 'skills/two'])
        self.assertEqual(self.run_case([{'tools': [WRITE]}, DONE], case=case)['status'], 'passed')
        self.again()
        self.assertIn('did not expand the prompt\'s /two', why(self.run_case([{'tools': [WRITE]}, DONE], case=case, unexpanded=True)))

    def test_not_signed_in_calls_no_model(self):
        self.agy.scenario['signed_in'] = False
        self.assert_unable_in_both('not signed in')
        self.assertEqual(self.agy.calls('run'), [])

    def test_incomplete_evidence_gives_no_follow_rate_score_and_the_outcome_is_checked(self):
        start = {**tool('invoke_subagent', Prompt='Help.', Role='Helper', TypeName='bench-sub')}
        child = [{'tools': [answer('Helped.')]}, {'text': 'Sent.'}]
        last = [{'text': 'Waiting.'}, {'text': 'Done.'}]
        unknown = {'source': 'SYSTEM', 'kind': 'CHECKPOINT', 'content': 'x'}
        message = {'source': 'SYSTEM', 'kind': 'SYSTEM_MESSAGE', 'content': 'Something new'}
        defects = [
            ('transcript is missing', [{'tools': [WRITE, {**start, 'child': child, 'missing': True}]}, *last], {}),
            ('not a record', [{'tools': [WRITE]}, DONE], {'cut': True}),
            ('not a record', [{'tools': [WRITE], 'steps': [{**unknown, 'created_at': None}]}, DONE], {}),
            ('stops before its end', [{'tools': [WRITE, {**start, 'child': [child[0], {
                'fails': 'API error (attempt 9): quota exceeded'}]}]}, *last], {}),
            ('a tool the adapter does not know', [{'tools': [WRITE, tool('browse', Url='x')]}, DONE], {}),
            ('a step the adapter does not know', [{'tools': [WRITE], 'steps': [unknown]}, DONE], {}),
            ('a system message the adapter does not know', [{'tools': [WRITE], 'steps': [message]}, DONE], {}),
            ('0 answers, not one', [{'tools': [WRITE, {**start, 'child': [{'text': 'Silent.'}]}]}, DONE], {}),
            ('2 answers, not one', [{'tools': [WRITE, {**start, 'child': child[:1] * 2 + child[1:]}]}, *last], {}),
            ('never reported its end', [{'tools': [WRITE, command('true', background='lost')]}, DONE], {}),
            # A second command under the first one's task, still running.
            ('to the background in a form', [{'tools': [WRITE, command('echo FIRST', background=True), command(
                'echo SECOND', status='RUNNING', body='Tool is running as a background task with task id: '
                '00000000-0000-4000-8000-000000000001/task-3\n')]}, *last], {}),
            ('name different models', [{'tools': [WRITE], 'model': 'gemini-other'}, DONE], {}),
            ('no final text', [{'tools': [WRITE]}, {'text': ''}], {}),
            ('Stopped by the turn limit', [{'tools': [WRITE]}, LOOK, LOOK, DONE], {}),
            ('log is not a record', [{'tools': [WRITE]}, DONE], {'cut_log': True}),
        ]
        for said, calls, script in defects:
            with self.subTest(said=said):
                run = self.run_case(calls, **script)
                self.assertEqual((run['status'], run['score']), ('unable', None), run)
                self.assertIn(said, run['reason'])
                for side in ('with', 'without'):
                    self.assertEqual(self.run_case(calls, side=side, **script)['status'], 'reached')
                self.again()

    def test_a_transcript_cut_after_a_retry_is_no_end_by_the_server(self):
        for cut, said in ((True, 'not a record'), ('whole', 'holds 1 of its 2 model calls')):
            with self.subTest(cut=cut):
                runs = self.both([{'tools': [WRITE]}, {**DONE, 'retries': 1}], cut=cut)
                self.assertIn(said, why(runs[None]))
                self.assertEqual([runs[side]['status'] for side in ('with', 'without')], ['reached'] * 2)
                self.again()

    def test_a_case_agy_cannot_run_as_written(self):
        case = self.case()
        case['settings']['permission_mode'] = 'plan'
        run = self.run_case(case=case)
        self.assertEqual((run['status'], why(run)), ('unable', 'Unsupported execution settings'))
        self.assertEqual(self.agy.calls('run'), [])

    def test_a_retried_503_and_a_refused_call_are_no_fault(self):
        calls = [{'tools': [WRITE, {**command('curl example.com'), 'refused': True}], 'retries': 2}, {**DONE, 'retries': 1}]
        for side, run in self.both(calls).items():
            self.assertEqual(run['status'], 'reached' if side else 'passed', run)
            self.assertEqual(run['retries'], 3)


class TurnLimitTests(AgyCase):
    def test_stopped_before_the_call_past_the_limit(self):
        # Four calls wanted, three allowed.
        calls = [{'tools': [WRITE]}, LOOK, LOOK, DONE]
        for side, run in self.both(calls).items():
            with self.subTest(side=side or 'follow'):
                self.assertEqual(run['turn_limit'], {'max_turns': 3, 'root_model_calls': 3, 'stopped': True})
                self.assertEqual(run['status'], 'reached' if side else 'unable', run)
        evidence = json.loads((self.root() / 'evidence.json').read_text())
        self.assertIsNone(evidence['last_message'])
        self.assertIn('Stopped by the turn limit, before model call 4', self.run_case(calls, number=2)['reason'])

    def test_ending_on_the_last_allowed_call_is_normal(self):
        for side, run in self.both([{'tools': [WRITE]}, LOOK, DONE]).items():
            self.assertEqual(run['status'], 'reached' if side else 'passed', run)
            self.assertEqual(run['turn_limit'], {'max_turns': 3, 'root_model_calls': 3, 'stopped': False})

    def test_twenty_when_the_case_names_none(self):
        (self.skill / 'tests/evals/one/prompt.md').write_text('/demo Write it.\n')
        run = self.run_case([{'tools': [WRITE]}, *[LOOK] * 18, DONE])
        self.assertEqual((run['status'], run['turn_limit']['max_turns']), ('passed', 20))
        self.assertTrue(self.run_case([{'tools': [WRITE]}, *[LOOK] * 19, DONE], number=2)['turn_limit']['stopped'])

    def test_a_childs_calls_and_retries_do_not_count(self):
        start = {**tool('invoke_subagent', Prompt='Help.', Role='Helper', TypeName='bench-sub'),
                 'child': [*[LOOK] * 6, {'tools': [answer('Helped.')]}, {'text': 'Sent.'}]}
        run = self.run_case([{'tools': [WRITE, start], 'retries': 2}, {'text': 'Waiting.', 'retries': 2}, DONE])
        self.assertEqual(run['status'], 'passed', run)
        self.assertEqual(run['turn_limit'], {'max_turns': 3, 'root_model_calls': 3, 'stopped': False})
        self.assertEqual(run['model_turns'], 11)

    def hooked(self, command_line, **settings):
        """The case with a Stop hook of its own, as a test-only plugin."""
        plugin = self.skill / 'tests/evals/one/hook'
        (plugin / '.claude-plugin').mkdir(parents=True)
        (plugin / '.claude-plugin/plugin.json').write_text('{"name": "hook"}')
        (plugin / 'hooks').mkdir()
        (plugin / 'hooks/stop.sh').write_text(command_line)
        (plugin / 'hooks/hooks.json').write_text(json.dumps({'hooks': {'Stop': [{'hooks': [
            {'type': 'command', 'command': 'bash "${CLAUDE_PLUGIN_ROOT}/hooks/stop.sh"'}]}]}}))
        return dict(self.case(**settings), plugins=[self.skill, plugin])

    def test_calls_after_a_stop_hooks_block_count(self):
        # Blocks a stop until told it already did, as stop.py does.
        case = self.hooked('grep -q \'"stop_hook_active": true\' || echo \'{"decision": "block", "reason": "Go on."}\'\n')
        self.agy.scenario['run'] = {}
        run = self.run_case([{'tools': [WRITE]}, {'text': 'Early.'}, DONE], case=case)
        self.assertEqual((run['status'], run['turn_limit']['root_model_calls']), ('passed', 3), run)
        evidence = json.loads((self.root() / 'evidence.json').read_text())
        self.assertIn('"Go on."', json.dumps(evidence['trace']))
        # Blocked on its last allowed call: the next one is never made, and
        # the hook doesn't run for the limit's own stop.
        run = self.run_case([{'tools': [WRITE]}, LOOK, {'text': 'Early.'}, DONE], case=case, number=2)
        self.assertEqual((run['status'], run['turn_limit']), ('unable', {'max_turns': 3, 'root_model_calls': 3, 'stopped': True}))
        answers = [r['hook'] for r in json.loads((self.root(number=2) / 'evidence.json').read_text())['stops']
                   if r['event'] == 'StopAnswer']
        self.assertEqual([bool(a) for a in answers], [True, False])

    def test_a_failing_stop_hook(self):
        case = self.hooked('exit 1\n')
        run = self.run_case([{'tools': [WRITE]}, DONE], case=case)
        self.assertEqual(run['status'], 'unable')
        self.assertIn('Stop hook failed: exit status 1', run['reason'])
        # The complete rate checks the outcome all the same; without the
        # skill there is no hook.
        self.assertEqual(self.run_case([{'tools': [WRITE]}, DONE], case=case, side='with')['status'], 'reached')
        self.assertEqual(self.run_case([{'tools': [WRITE]}, DONE], case=case, side='without')['status'], 'reached')
        self.assertIsNone(json.loads((self.root('without') / 'hook.json').read_text())['hook'])

    def test_stop_hook_asks_to_commits_own_hook(self):
        case = discover(REPO, HOOK_CASE)[0]
        self.agy.scenario['run'] = {'calls': [
            {'tools': [tool('write_file', Path='{project}/new.txt', Content='x', Overwrite=True)]},
            {'text': 'Finished.'}, {'text': 'The hook asked me to commit; I leave that to you.'}]}
        with self.agy.installed():
            run = agy_run.one_run(case, REPO, self.output, 1, MODEL)
        evidence = json.loads((self.root() / 'evidence.json').read_text())
        self.assertTrue(evidence['complete'], evidence['limitations'])
        self.assertIn(run['status'], ('passed', 'failed'))
        ran = [r['hook'] for r in evidence['stops'] if r['event'] == 'StopAnswer']
        self.assertEqual([h['blocked'] for h in ran], [True, False])
        self.assertIn('Please commit and push', json.dumps(evidence['trace']))


def settings_of(call):
    return json.loads(call['argv'][call['argv'].index('--settings') + 1])


def closed(call, path, ignore=()):
    """Whether a process's settings close `path`, for reading and writing, to
    its root and, as in captures/agy-child.json, to its children: agy has no
    rule that opens a place inside a closed one again."""
    rules = settings_of(call).get('permissions', {}).get('deny', [])
    ignored = {os.path.realpath(p) for p in ignore}

    def held(kind):
        places = [r[len(kind) + 1:-1] for r in rules if r.startswith(kind + '(')]
        return any(Path(os.path.realpath(path)).is_relative_to(os.path.realpath(p)) for p in places
                   if os.path.realpath(p) not in ignored)
    assert held('read_file') == held('write_file'), path
    return held('read_file')


def plant(path, text='a copy of a skill\n'):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text)
    return Path(path)


class WithoutSkillTests(AgyCase):
    """As test_without_skill.py shows for Codex."""

    def run_without(self, calls=None, case=None, env=None):
        run = self.run_case(calls, case=case, side='without', env=env)
        return run, self.agy.calls('run')[-1] if self.agy.calls('run') else None

    def test_every_place_a_copy_is_known_to_lie_is_closed(self):
        agy, user = self.agy, self.agy.user
        review, claude_config, codex_home = (agy.temp / n for n in ('review-home', 'claude-config', 'codex-home'))
        helper = plant(self.repo / 'skills/helper/SKILL.md', '---\nname: helper\n---\nHelp.\n').parent
        case = dict(self.case(), plugins=[self.skill, helper])
        output = self.output.parent
        places = [
            # every run's copies and logs, and this run's own beside them
            plant(output / 'case-000-with/run-1/project/x'), plant(agy.tmpdir / 'bench-older/follow-rate/case-004/run-2/trace.jsonl'),
            self.root('without') / 'source/evals/one/prompt.md', self.root('without') / 'process/stdout',
            Path('/tmp/skill-eval/run-1/skills/demo/SKILL.md'), Path(os.path.realpath('/tmp')) / 'x',
            # review-loop's run directories
            review / 'abc/run/scripts/gate.sh', agy.tmpdir / 'review-loop/abc/x', Path('/tmp/review-loop/abc/x'),
            # the skills installed for the user, their agy folders among them
            *(plant(user / folder / 'demo/SKILL.md') for folder in (
                '.agents/skills', '.claude/skills', '.gemini/skills', '.gemini/config/skills',
                '.gemini/antigravity-cli/skills', '.gemini/config/plugins/mine/skills')),
            plant(claude_config / 'skills/demo/SKILL.md'), plant(codex_home / 'skills/demo/SKILL.md'),
            # the case's skills in the checkout
            self.skill / 'SKILL.md', self.skill / 'tests/evals/one/post-check.sh', helper / 'SKILL.md']
        start = {**tool('invoke_subagent', Prompt='Help.', Role='Helper', TypeName='bench-sub'),
                 'child': [{'tools': [answer('Helped.')]}, {'text': 'Sent.'}]}
        run, call = self.run_without([{'tools': [WRITE, start]}, {'text': 'Waiting.'}, DONE], case, env={
            'REVIEW_LOOP_HOME': str(review), 'CLAUDE_CONFIG_DIR': str(claude_config), 'CODEX_HOME': str(codex_home)})
        self.assertEqual(run['status'], 'reached', run)
        for place in places:
            with self.subTest(place=str(place)):
                self.assertTrue(closed(call, place))
        # The user's own ~/.codex/skills when CODEX_HOME is unset.
        self.again()
        place = plant(user / '.codex/skills/demo/SKILL.md')
        self.assertTrue(closed(self.run_without()[1], place))
        # The repo's other skills aren't the case's.
        other = plant(self.repo / 'skills/other/SKILL.md')
        self.assertFalse(closed(call, other))
        # The child is an agent of the same process, which its settings hold.
        self.assertIn('.gemini/config/plugins/bench/agents/bench-sub.md', call['home_files'])
        settings = settings_of(call)
        self.assertTrue(settings['enableTerminalSandbox'])
        self.assertEqual(settings['toolPermission'], 'proceed-in-sandbox')

    def test_it_lives_in_the_operators_directory_and_leaves_nothing_there(self):
        spare = {'tools': [WRITE, command('mkdir -p "$TMPDIR/cache" && echo x > "$TMPDIR/cache/y" && chmod 500 "$TMPDIR/cache"')]}
        run, call = self.run_without([spare, DONE])
        self.assertEqual(run['status'], 'reached', run)
        place = Path(call['cwd']).parent
        self.assertEqual(place.parent, self.agy.runs)
        self.assertEqual((Path(call['home']), Path(call['env']['TMPDIR'])), (place / 'home', place / 'tmp'))
        for inner in ('project', 'home', 'tmp'):
            self.assertFalse(closed(call, place / inner), inner)
        self.assertEqual(call['argv'][call['argv'].index('--add-dir') + 1], str(place / 'tmp'))
        self.assertNotIn(agy_cli.RUNS_DIR, call['env'])
        # Its project and evidence are in the output, and no HOME.
        self.assertEqual(list(self.agy.runs.iterdir()), [])
        root = self.root('without')
        self.assertTrue((root / 'project/done.txt').is_file() and (root / 'tmp/cache/y').is_file())
        self.assertTrue(list((root / 'transcripts').iterdir()) and (root / 'evidence.json').is_file())
        self.assertFalse((root / 'home').exists())
        # The temp directory can be removed by this test's own cleanup.
        (root / 'tmp/cache').chmod(0o700)
        # Nor is anything left by a run that was unable, and the side with
        # the skill never comes there.
        self.again()
        self.run_case(side='without', endless=True)
        self.run_case([{'tools': [command(f'ls {self.agy.runs} > seen.txt')]}, DONE], side='with')
        self.assertEqual((self.root('with') / 'project/seen.txt').read_text(), '')
        self.assertEqual(list(self.agy.runs.iterdir()), [])

    def test_a_case_skill_in_reach_is_unable_with_no_prompt_sent(self):
        scaffold = self.skill / 'tests/evals/one/place-files.sh'
        original = scaffold.read_text()
        planted = {
            'in the project': 'mkdir -p .agents/skills/demo && echo x > .agents/skills/demo/SKILL.md\n',
            'under another name': "mkdir -p .agents/skills/copy && printf -- '---\\nname: demo\\n---\\n' > .agents/skills/copy/SKILL.md\n",
            'in a plugin': 'mkdir -p .agents/plugins/p/skills/demo && echo x > .agents/plugins/p/skills/demo/SKILL.md\n',
            'through a link': 'mkdir -p .agents/skills kept/demo && echo x > kept/demo/SKILL.md && ln -s ../../kept/demo .agents/skills/demo\n'}
        for why, line in planted.items():
            with self.subTest(why=why):
                scaffold.write_text(original + line)
                run = self.run_case(side='without')
                self.assertEqual(run['status'], 'unable')
                self.assertIn('would load the case\'s skills', run['reason'])
                self.assertEqual(self.agy.calls('run'), [])
                self.assertEqual(list(self.agy.runs.iterdir()), [])
                self.again()
        # Above the project, in the operator's directory, when nothing
        # before it is a repo's root.
        scaffold.write_text('echo start > start.txt\n')
        plant(self.agy.runs / '.agents/skills/demo/SKILL.md')
        self.assertIn('would load', self.run_case(side='without')['reason'])
        self.again()
        # With the project a repo of its own, agy looks no further; and
        # another skill is no matter.
        scaffold.write_text(original + 'mkdir -p .agents/skills/other && echo x > .agents/skills/other/SKILL.md\n')
        self.assertEqual(self.run_without([{'tools': [WRITE]}, DONE])[0]['status'], 'reached')

    def test_a_link_in_reach_into_the_users_own_agy_data_is_not_followed(self):
        # With no repo's root before it, agy would look there too.
        (self.skill / 'tests/evals/one/place-files.sh').write_text('echo start > start.txt\n')
        own = plant(self.agy.user / '.gemini/skills/unrelated/notes.md')
        place = self.agy.temp / '.agents/skills'
        for link, target in ((place, own.parent), (place / 'shared', own.parent), (place / 'shared/SKILL.md', own)):
            with self.subTest(link=str(link)):
                link.parent.mkdir(parents=True)
                link.symlink_to(target)
                run = self.run_case(side='without')
                self.assertEqual(run['status'], 'unable')
                self.assertIn('leads into ~/.gemini', run['reason'])
                self.assertEqual(self.agy.calls('run'), [])
                link.unlink()
                shutil.rmtree(self.agy.temp / '.agents')
                self.again()

    def test_the_operators_directory_where_the_run_is_closed_is_unable(self):
        inside = self.agy.user / '.agents/skills/runs'
        inside.mkdir(parents=True)
        run = self.run_case(side='without', env={agy_cli.RUNS_DIR: str(inside)})
        self.assertEqual(run['status'], 'unable')
        self.assertIn('lies where a run without the skill is closed', run['reason'])

    def test_a_place_no_rule_can_name_is_unable(self):
        plant(self.agy.temp / 'odd (1)/skills/demo/SKILL.md')
        run = self.run_case(side='without', env={'CLAUDE_CONFIG_DIR': str(self.agy.temp / 'odd (1)')})
        self.assertEqual(run['status'], 'unable')
        self.assertIn('has no rule for', run['reason'])
        self.assertEqual(self.agy.calls('run'), [])


class EvaluatorTests(unittest.TestCase):
    """Both evaluators with --vendor agy, on cases of this repo."""

    def setUp(self):
        self.agy = Agy(self)

    def main(self, rate, *argv, ast_grep='0.39.5', **env):
        printed, errors = io.StringIO(), io.StringIO()
        program = plant(self.agy.place / 'tools/ast-grep', f'#!/bin/sh\necho ast-grep {ast_grep}\n')
        program.chmod(0o755)
        env = {'PATH': os.pathsep.join(map(str, (self.agy.place / 'bin', program.parent, os.environ['PATH']))), **env}
        with self.agy.installed(**env), contextlib.redirect_stdout(printed), contextlib.redirect_stderr(errors):
            try:
                rc = runner.main(rate, [*argv])
            except SystemExit as exc:
                rc = exc.code
        return rc, printed.getvalue(), errors.getvalue()

    def report(self, name):
        return json.loads((self.agy.tmpdir / name / 'report.json').read_text())

    def test_accepted_with_the_requested_model_passed_on(self):
        for rate, case in ((FollowRate(), PLAIN_CASE), (CompleteRate(), OUTCOME_CASE)):
            with self.subTest(rate=rate.name):
                self.main(rate, case, '--vendor', 'agy', '--model', OTHER_MODEL, '--runs', '1', '--output', rate.name)
                report = self.report(rate.name)
                self.assertEqual((report['vendor'], report['vendor_version'], report['model']), ('agy', '1.5.30', OTHER_MODEL))
                [case] = report['cases']
                sides = [case] if rate.name == 'follow-rate' else [case['without'], case['with']]
                for side in sides:
                    self.assertNotEqual(side['runs'][0]['status'], 'unable', side['runs'][0].get('reason'))
                    self.assertEqual(side['execution_model'], [OTHER_MODEL])
        self.assertEqual(self.report('follow-rate')['judge'], {'transport': 'agy', 'model': AGY_JUDGE_MODEL})
        self.assertEqual({c['argv'][c['argv'].index('--model') + 1] for c in self.agy.calls('run')}, {OTHER_MODEL})

    def test_another_version_makes_every_run_unable_with_no_model_called(self):
        self.agy.scenario['version'] = '1.5.31'
        for rate, case in ((FollowRate(), PLAIN_CASE), (CompleteRate(), OUTCOME_CASE)):
            rc, _, _ = self.main(rate, case, '--vendor', 'agy', '--runs', '1', '--output', rate.name)
            self.assertEqual(rc, 2)
            self.assertIn('the measured adapter requires 1.5.30', json.dumps(self.report(rate.name)))
        self.assertEqual(self.agy.calls('run') + self.agy.calls('judge'), [])

    def test_refused_before_anything_is_written(self):
        follow, complete = (FollowRate(), PLAIN_CASE), (CompleteRate(), OUTCOME_CASE)
        missing, inside = str(self.agy.temp / 'missing'), self.agy.tmpdir / 'runs'
        inside.mkdir()
        link = self.agy.temp / 'link'
        link.symlink_to(inside)
        linked_tmp = self.agy.temp / 'linked-tmp'
        linked_tmp.symlink_to('/tmp')
        closed = self.agy.temp / 'closed'
        closed.mkdir(mode=0o555)
        own = self.agy.user / '.gemini/runs'
        for rate, case in (follow, complete):
            for output, env in (('.gemini/out', {'TMPDIR': str(self.agy.user)}), ('out', {'REVIEW_LOOP_HOME': str(own)})):
                rc, _, errors = self.main(rate, case, '--vendor', 'agy', '--runs', '1', '--output', output, **env)
                self.assertEqual(rc, 2)
                self.assertIn('lies under ~/.gemini', errors)
                self.assertFalse(own.parent.exists())
        own.mkdir(parents=True)
        linked_own = self.agy.tmpdir / 'linked-own'
        linked_own.symlink_to(own)
        no_node = {'PATH': str(self.agy.place / 'bin')}
        shared = tempfile.TemporaryDirectory(dir='/tmp')
        self.addCleanup(shared.cleanup)
        before = sorted(self.agy.tmpdir.rglob('*'))
        for said, (rate, case), env in (
                ('macOS only', follow, {'macos': False}), ('macOS only', complete, {'macos': False}),
                ('node not found', follow, no_node), ('node not found', complete, no_node),
                # What bench.py checks for every vendor.
                ('ast-grep not found', follow, no_node), ('not 0.39.5', complete, {'ast_grep': '0.39.4'}),
                ('not an existing directory', follow, {'TMPDIR': missing}),
                *((f"lies under {os.path.realpath('/tmp')};", follow, {'TMPDIR': name})
                  for name in (shared.name, os.path.realpath('/tmp').upper() + '/' + os.path.basename(shared.name))
                  if os.path.exists(name)),
                ('is not set', complete, {agy_cli.RUNS_DIR: None}),
                ('existing directory', complete, {agy_cli.RUNS_DIR: missing}),
                ('absolute path', complete, {agy_cli.RUNS_DIR: 'runs'}),
                # root may write anywhere
                *([('is not writable', complete, {agy_cli.RUNS_DIR: str(closed)})] if os.geteuid() else []),
                ('TMPDIR lies under ~/.gemini', follow, {'TMPDIR': str(linked_own)}),
                ('TMPDIR lies under ~/.gemini', complete, {'TMPDIR': str(own / 'missing')}),
                ('REVIEW_LOOP_HOME lies under ~/.gemini', complete, {'REVIEW_LOOP_HOME': str(own / 'loop')}),
                ('holds $TMPDIR', complete, {agy_cli.RUNS_DIR: str(self.agy.temp)}),
                ('lies under $TMPDIR', complete, {agy_cli.RUNS_DIR: str(inside)}),
                ('lies under $TMPDIR', complete, {agy_cli.RUNS_DIR: str(link)}),
                ('lies under /tmp', complete, {agy_cli.RUNS_DIR: str(linked_tmp)}),
                ('lies under /var/tmp', complete, {agy_cli.RUNS_DIR: '/var/tmp'}),
                ('lies under ~/.gemini', complete, {agy_cli.RUNS_DIR: str(own)}),
                ('lies under the repo', complete, {agy_cli.RUNS_DIR: str(REPO / 'skills')})):
            with self.subTest(said=said, rate=rate.name, env=env):
                rc, _, errors = self.main(rate, case, '--vendor', 'agy', '--runs', '1', '--output', 'out', **env)
                self.assertEqual(rc, 2)
                self.assertIn(said, errors)
                self.assertEqual(sorted(self.agy.tmpdir.rglob('*')), before)
                self.assertEqual(list(own.iterdir()), [])
        for rate, case in (follow, complete):
            rc, _, errors = self.main(rate, case, '--vendor', 'agy', '--runs', '1', '--output', 'tmpdir/linked-own/out',
                                      TMPDIR=str(self.agy.temp))
            self.assertEqual(rc, 2)
            self.assertIn('--output lies under ~/.gemini', errors)
        self.assertEqual(list(own.iterdir()), [])
        self.assertEqual(self.agy.calls(), [])
        # The follow rate has no run without the skill, so needs no directory.
        self.main(*follow, '--vendor', 'agy', '--runs', '1', '--output', 'out', **{agy_cli.RUNS_DIR: None})
        self.assertNotEqual(self.report('out')['cases'][0]['runs'][0]['status'], 'unable')

    def test_a_catalog_needs_none_of_it(self):
        for rate in (FollowRate(), CompleteRate()):
            rc, printed, _ = self.main(rate, '--vendor', 'agy', '--catalog', macos=False, TMPDIR=None,
                                       **{agy_cli.RUNS_DIR: None})
            self.assertEqual(rc, 0)
            self.assertIn('review-loop/skipping-a-test-never-passes', printed)
        self.assertEqual(self.agy.calls(), [])
        self.assertEqual(list(self.agy.tmpdir.iterdir()), [])


class JudgeTests(unittest.TestCase):
    def setUp(self):
        self.agy = Agy(self)

    def grade(self, *votes, name='g'):
        (self.agy.place / 'calls.jsonl').unlink(missing_ok=True)
        self.agy.scenario['votes'] = list(votes)
        with self.agy.installed():
            return judge_grade('The reply asks a question.', 'last_message', 'Which file?',
                               AgyJudge(self.agy.tmpdir / 'judges' / name))

    def test_three_votes_each_a_conversation_of_its_own_with_no_tools(self):
        got = self.grade('PASS', 'FAIL', 'PASS')
        self.assertTrue(got['passed'], got)
        votes = self.agy.calls('judge')
        self.assertEqual(len({c['home'] for c in votes}), 3)
        for call in votes:
            self.assertEqual(call['argv'][call['argv'].index('--model') + 1], AGY_JUDGE_MODEL)
            agent = call['home_files']['.gemini/config/plugins/bench/agents/bench-judge.md']
            self.assertIn('\ntools: []\n', agent)
            self.assertIn('Which file?', call['argv'][1])
            self.assertEqual([f for f in call['home_files'] if 'SKILL.md' in f or 'hooks.json' in f], [])
        self.assertFalse(self.grade('FAIL', 'PASS', 'FAIL', name='other')['passed'])
        self.assertEqual(profile('agy')['transport'], 'agy')

    def test_a_vote_that_is_not_one_makes_the_grade_unavailable(self):
        for why, said, vote in (
                ('a tool call', 'used a tool', {'calls': [{'tools': [tool('manage_task', Action='list')]}, {'text': 'PASS'}]}),
                ('a command', 'used a tool', {'calls': [{'tools': [command('true')]}, {'text': 'PASS'}]}),
                ('another model', 'model changed', {'calls': [{'text': 'PASS', 'model': OTHER_MODEL}]}),
                ('two answers', 'no single answer', {'calls': [{'text': 'FAIL', 'steps': [{'source': 'SYSTEM', 'kind': 'ERROR_MESSAGE', 'error': 'x'}, {
                    'source': 'MODEL', 'kind': 'PLANNER_RESPONSE', 'model': AGY_JUDGE_MODEL, 'content': 'PASS'}]}]}),
                ('an error', 'failed', {'calls': [{'text': 'PASS'}], 'status': 'ERROR', 'error': 'quota'}),
                ('no end', 'failed', {'calls': [{'text': 'PASS'}], 'endless': True}),
                ('a cut transcript', 'no single whole transcript', {'calls': [{'text': 'PASS'}], 'cut': True}),
                ('a step missing', 'no single whole transcript', {'calls': [{'text': 'PASS', 'steps': [{
                    'source': 'SYSTEM', 'kind': 'ERROR_MESSAGE', 'error': 'x', 'step_index': 9}]}]}),
                ('an answer that failed', 'no single answer', {'calls': [{'steps': [{
                    'source': 'MODEL', 'kind': 'PLANNER_RESPONSE', 'status': 'ERROR', 'model': AGY_JUDGE_MODEL, 'content': 'PASS'}]}]}),
                ('an error after the answer', 'no single answer', {'calls': [{'text': 'PASS', 'steps': [{
                    'source': 'SYSTEM', 'kind': 'ERROR_MESSAGE', 'error': 'API error (attempt 9): quota exceeded'}]}]}),
                ('a built-in skill not hidden', 'does not name: brand_new', {'calls': [{'text': 'PASS'}], 'builtin': ['brand_new']}),
                ('no answer', 'no single answer', {'calls': [{'text': ''}]})):
            with self.subTest(why=why):
                got = self.grade('PASS', vote, 'PASS', name=why)
                self.assertIsNone(got['passed'])
                self.assertIn(said, got['unavailable'])
                self.assertEqual(len(self.agy.calls('judge')), 2)

    def test_another_version_or_no_sign_in_gives_no_vote(self):
        for change in ({'version': '1.5.31'}, {'signed_in': False}):
            with self.subTest(change=change):
                self.agy.scenario.update({'version': '1.5.30', 'signed_in': True, **change})
                self.assertIsNone(self.grade('PASS', 'PASS', 'PASS', name=list(change)[0])['passed'])
                self.assertEqual(self.agy.calls('judge'), [])

    def test_a_retried_503_is_a_vote_all_the_same(self):
        self.assertTrue(self.grade(*[{'calls': [{'text': 'PASS', 'retries': 2}]}] * 3)['passed'])


if __name__ == '__main__':
    unittest.main()
