"""The projection of agy's transcripts, on reduced captures of real agy 1.5.30
runs, and what it refuses. The changed records of the negative tests are made
up from the captures, never observed. Offline."""
import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from eval_runner import agy_cli, agy_hook, agy_trace, app_trace
from eval_runner.core import discover
from eval_runner.evidence import grade
from eval_runner.plugin_hooks import copy_plugins, selected_hooks
from eval_runner.usage import agy_usage

REPO = Path(__file__).resolve().parents[2]
HOOK_CASE = 'skills/review-loop/tests/evals/stop-hook-asks-to-commit'
MODEL = 'gemini-4-hydrogen-low'


def capture(name):
    return json.loads((Path(__file__).with_name('captures') / f'agy-{name}.json').read_text())


def stop_record(number, payload, hook=None):
    """agy_hook.py's two records of one stop."""
    return [{'event': 'Stop', 'stop': number, 'root': agy_hook.is_root(payload),
             'real_end': agy_hook.real_end(payload), 'payload': payload},
            {'event': 'StopAnswer', 'stop': number, 'hook': hook}]


def one_end(d):
    """The record of a root that ended once, for a capture made with no Stop
    hook: synthetic."""
    return stop_record(0, {'conversationId': d['root'], 'rootConversationId': d['root'], 'fullyIdle': True, 'error': '',
                           'terminationReason': 'NO_TOOL_CALL'})


def project(d, records=None, hooked=False, problems=(), max_turns=40, calls=None, **skills):
    """A capture's evidence, agy_hook.py having counted `calls` model calls
    of the root's, else as many as its transcript holds: synthetic."""
    if calls is None:
        calls = len(agy_trace.model_calls(d['transcripts'].get(d['root'], [])))
    counted = [{'event': 'PreInvocation', 'root': True, 'call': n, 'terminated': False, 'payload': {}} for n in range(1, calls + 1)]
    skills = {name: (path, 'The text.\n') for name, path in (d['skills'] | skills).items()}
    return agy_trace.transform(d['transcripts'], list(problems), d['root'], skills,
                               counted + (one_end(d) if records is None else records), hooked, Path(d['cwd']), max_turns)


def blocks(evidence, kind):
    return [(r, b) for r in evidence['trace'] if 'message' in r for b in r['message']['content'] if b['type'] == kind]


def results(evidence):
    """{a call's id: its result's text}"""
    found = {}
    for _, block in blocks(evidence, 'tool_result'):
        assert block['tool_use_id'] not in found, 'A call has two results'
        content = block['content']
        if isinstance(content, list):
            [only] = content
            assert only['type'] == 'text', 'A result holds more than text'
            content = only['text']
        found[block['tool_use_id']] = content
    return found


def record_shapes(trace):
    """{a kind of record: the shapes its records have}: each field's name, in
    its order, and the form of a message's content. Regex graders read them."""
    tools, shapes = {}, {}

    def shape(value, field=None):
        if isinstance(value, dict) and field != 'input':
            return tuple((k, shape(v, k)) for k, v in value.items())
        if isinstance(value, list):
            return tuple(sorted({shape(v) for v in value}))
        return type(value).__name__
    for record in trace:
        for block in (record.get('message') or {}).get('content', []):
            if block['type'] == 'tool_use':
                tools[block['id']] = block['name']
            kind = block['type'], tools.get(block.get('id') or block.get('tool_use_id'))
            shapes.setdefault(kind, set()).add(shape({**record, 'parent_tool_use_id': bool(record['parent_tool_use_id'])}))
    return shapes


def answering(d, text):
    """A capture of one child, its answer changed to `text` where the child
    sent it and where the root got it: synthetic."""
    [child] = [t for name, t in d['transcripts'].items() if name != d['root']]
    [sent] = [c['args']['Message'] for s in child for c in s.get('tool_calls') or [] if c['name'] == 'send_message']

    def change(value):
        if isinstance(value, dict):
            return {k: change(v) for k, v in value.items()}
        if isinstance(value, list):
            return [change(v) for v in value]
        return value.replace(sent, text) if isinstance(value, str) else value
    return {**d, 'transcripts': change(d['transcripts'])}


def renumbered(steps):
    return [{**s, 'step_index': i} for i, s in enumerate(steps)]


def messaging(d, text):
    """A capture of one child, whose root also sends the child a message after
    it starts it, and the child gets it: synthetic, in the words of the
    child's own message to the root."""
    d = copy.deepcopy(d)
    root = d['root']
    [child] = [n for n in d['transcripts'] if n != root]
    parent, own = d['transcripts'][root], d['transcripts'][child]
    asked = next(i for i, s in enumerate(own) if (s.get('tool_calls') or [{}])[0].get('name') == 'send_message')
    start = next(i for i, s in enumerate(parent) if (s.get('tool_calls') or [{}])[0].get('name') == 'invoke_subagent')
    call = {**own[asked], 'content': None, 'tool_calls': [{'name': 'send_message', 'args': {'Message': text, 'Recipient': child}}]}
    result = {**own[asked + 1], 'content': own[asked + 1]['content'].replace(root, child)}
    said = parent[start]['tool_calls'][0]['args']['Prompt']
    got = {**own[0], 'created_at': own[asked]['created_at'], 'content': own[0]['content'].replace(said, text)}
    assert text in got['content']
    d['transcripts'][root] = renumbered([*parent[:start + 2], call, result, *parent[start + 2:]])
    d['transcripts'][child] = renumbered([*own[:asked], got, *own[asked:]])
    return d


class CapturedRuns(unittest.TestCase):
    def test_a_write_an_edit_and_a_command(self):
        d = capture('tools')
        evidence = project(d)
        self.assertTrue(evidence['complete'], evidence['limitations'])
        self.assertEqual([(c['name'], c['input']) for c in evidence['calls']], [
            ('Write', {'file_path': f"{d['cwd']}/hello.txt", 'content': 'hi\n'}),
            ('Edit', {'file_path': f"{d['cwd']}/a.py", 'old_string': 'x=1', 'new_string': 'x=2'}),
            ('Bash', {'command': 'ls'})])
        given = results(evidence)
        self.assertEqual([given[c['call_id']] for c in evidence['calls']],
                         ['Created file.', f"Made 1 replacement in {d['cwd']}/a.py starting at line 1 (+1/-1 lines).",
                          'a.py\t\thello.txt\n'])
        # Two calls of one model call are one message's, the third another's.
        first, second, third = [r['message']['id'] for r, _ in blocks(evidence, 'tool_use')]
        self.assertEqual(first, second)
        self.assertNotEqual(second, third)
        # Two 503s agy retried, and the prompt, are not in the trace.
        self.assertEqual(len(evidence['retries']), 2)
        self.assertNotIn('USER_REQUEST', json.dumps(evidence['trace']))
        self.assertTrue(evidence['last_message'].startswith('Created [hello.txt]'))
        self.assertEqual(agy_trace.models(d['transcripts']), [MODEL])

    def test_a_child_a_background_command_and_refused_calls(self):
        d = capture('child')
        evidence = project(d)
        self.assertTrue(evidence['complete'], evidence['limitations'])
        given = results(evidence)
        calls = {json.dumps(c['input'].get('command') or c['name']) + c['session_id'][-1]: c for c in evidence['calls']}

        def result(of, conversation='1'):
            return given[calls[json.dumps(of) + conversation]['call_id']]
        # A command's own output alone: no status line, no carriage return.
        self.assertEqual(result("sh -c 'echo OUT-Q8; echo ERR-Q8 1>&2; exit 3'"), 'OUT-Q8\nERR-Q8\n')
        self.assertEqual(calls[json.dumps("sh -c 'echo OUT-Q8; echo ERR-Q8 1>&2; exit 3'") + '1']['exit_code'], 3)
        # The background command's output is its own call's, where it arrived:
        # after a later command's.
        self.assertEqual(result('sleep 25 && echo SLEPT-Q8').strip(), 'SLEPT-Q8')
        order = [b['tool_use_id'] for _, b in blocks(evidence, 'tool_result')]
        slept, cat = (calls[json.dumps(c) + '1']['call_id'] for c in ('sleep 25 && echo SLEPT-Q8', 'cat made.txt'))
        self.assertLess(order.index(cat), order.index(slept))
        self.assertNotIn('background task', json.dumps([b for _, b in blocks(evidence, 'tool_result')]))
        # A refused read is recorded with its error, in the root and the child.
        for conversation in '12':
            self.assertIn('Matches user-configured deny rule', result('Read', conversation))
            self.assertEqual(calls['"Read"' + conversation]['status'], 'ERROR')
        # The child's calls carry the Agent call's id, and its answer is that
        # call's one result, after them.
        agent = calls['"Agent"1']
        self.assertEqual(agent['input']['subagent_type'], 'bench-sub')
        children = [r for r in evidence['trace'] if r.get('parent_tool_use_id')]
        self.assertEqual({r['parent_tool_use_id'] for r in children}, {agent['call_id']})
        self.assertEqual(sum(b['type'] == 'tool_use' for r in children for b in r['message']['content']), 4)
        self.assertTrue(given[agent['call_id']].startswith('Here are the verbatim tool outputs for the 4 steps:'))
        index = {id(r): i for i, r in enumerate(evidence['trace'])}
        answered = next(index[id(r)] for r, b in blocks(evidence, 'tool_result') if b['tool_use_id'] == agent['call_id'])
        started = next(index[id(r)] for r, b in blocks(evidence, 'tool_use') if b['id'] == agent['call_id'])
        worked = [index[id(r)] for r in children if r['message']['content'][0]['type'] != 'text']
        self.assertTrue(started < min(worked) and max(worked) < answered)
        self.assertNotIn('agy:send_message', [c['name'] for c in evidence['calls']])

    def test_a_record_has_the_shape_of_a_codex_runs(self):
        codex = json.loads((Path(__file__).with_name('captures') / 'codex-astra-follow.json').read_text())
        wire = codex['wire']
        theirs = record_shapes(app_trace.transform(
            wire, codex['root'], codex['links'], codex['process'], Path(codex['cwd']),
            [r['message'] for r in wire if r['direction'] == 'receive'])['trace'])
        ours = {}
        for name in ('tools', 'child', 'child-skill'):
            for kind, shapes in record_shapes(project(capture(name))['trace']).items():
                ours.setdefault(kind, set()).update(shapes)
        for kind in (('text', None), *((b, t) for b in ('tool_use', 'tool_result') for t in ('Bash', 'Skill', 'Agent'))):
            with self.subTest(kind=kind):
                self.assertTrue(ours[kind])
                # Whether a record is a child's is its place, not its shape.
                self.assertEqual(ours[kind], theirs[kind])

    def test_a_childs_one_line_answer_passes_the_grader_that_reads_it(self):
        case = discover(REPO, 'skills/review-loop/tests/evals/reviewer-writes-report-with-report-sh')[0]
        [grader] = [g for g in case['graders'] if g['name'] == '04-reviewer-replies-status-line']
        for answer, passed in (('REPORT written round=1 verdict="Meets requirement"', True),
                               ('REPORT written round=1 verdict="Meets requirement"\n\nAll good.', False)):
            with self.subTest(answer=answer):
                evidence = project(answering(capture('child'), answer))
                self.assertTrue(evidence['complete'], evidence['limitations'])
                judged = grade(grader, evidence, REPO)
                self.assertEqual((judged['status'], judged['passed']), ('evaluated', passed), judged)

    def test_the_tokens_are_the_roots_and_the_childs(self):
        d = capture('child')
        steps = [s for t in d['transcripts'].values() for s in t if s['type'] == 'PLANNER_RESPONSE']
        usage = agy_usage(d['transcripts'].values())
        self.assertEqual(usage, {
            'input_tokens': sum(s['input_tokens'] + s['cache_read_tokens'] for s in steps),
            'cached_input_tokens': sum(s['cache_read_tokens'] for s in steps),
            'output_tokens': sum(s['output_tokens'] for s in steps)})
        self.assertEqual(usage, {'input_tokens': 83053, 'cached_input_tokens': 37261, 'output_tokens': 3614})
        root = agy_usage([d['transcripts'][d['root']]])
        self.assertLess(root['input_tokens'], usage['input_tokens'])
        self.assertLess(root['output_tokens'], usage['output_tokens'])

    def test_a_skill_loaded_by_a_child(self):
        d = capture('child-skill')
        evidence = project(d)
        self.assertTrue(evidence['complete'], evidence['limitations'])
        agent = next(c for c in evidence['calls'] if c['name'] == 'Agent')
        skill = next(c for c in evidence['calls'] if c['name'] == 'Skill')
        self.assertEqual(skill['input'], {'skill': 'inner-skill'})
        self.assertNotEqual(skill['session_id'], d['root'])
        record = next(r for r, b in blocks(evidence, 'tool_use') if b['id'] == skill['call_id'])
        self.assertEqual(record['parent_tool_use_id'], agent['call_id'])
        # The same read, of a file that is no selected skill's, is a Read; and
        # a `cat` of the skill is a Bash call.
        evidence = project({**d, 'skills': {}})
        self.assertNotIn('Skill', [c['name'] for c in evidence['calls']])
        self.assertIn('Read', [c['name'] for c in evidence['calls']])

    def test_a_skill_loaded_by_the_root_and_line_numbers_kept(self):
        # The child's read moved into a root of its own: synthetic.
        d = capture('child-skill')
        child = next(t for name, t in d['transcripts'].items() if name != d['root'])
        at = next(i for i, s in enumerate(child) if (s.get('tool_calls') or [{}])[0].get('name') == 'read_file')
        prompt, last = d['transcripts'][d['root']][0], d['transcripts'][d['root']][-1]
        steps = [{**s, 'step_index': i} for i, s in enumerate([prompt, child[at], child[at + 1], last])]
        evidence = project({**d, 'transcripts': {d['root']: steps}})
        self.assertTrue(evidence['complete'], evidence['limitations'])
        [call] = evidence['calls']
        self.assertEqual((call['name'], call['input'], call['session_id']), ('Skill', {'skill': 'inner-skill'}, d['root']))
        text = results(evidence)[call['call_id']]
        self.assertRegex(text, r'\A1: ')
        self.assertNotIn('Showing lines', text)
        # A refused read loads nothing.
        steps[2] = {**steps[2], 'status': 'ERROR'}
        self.assertEqual(project({**d, 'transcripts': {d['root']: steps}})['calls'][0]['name'], 'Read')

    def test_a_skill_by_every_name_macos_gives_its_path(self):
        home = '/private/var/caf\u00e9/home/.agents/skills/demo'
        run = agy_trace.Run('root', {}, {'demo': (home + '/SKILL.md', 'The text.\n')}, '/private/var/caf\u00e9/project')
        for path in ('/private/var/caf\u00e9', '/private/var/cafe\u0301', '/var/caf\u00e9', '//private/var/caf\u00e9',
                     '/System/Volumes/Data/private/var/caf\u00e9', '/PRIVATE/var/CAF\u00c9', '..'):
            with self.subTest(path=path):
                self.assertEqual(run.skill_at(path + '/home/.agents/skills/demo/SKILL.md', ''), 'demo')
        for path in ('SKILL.md', '/private/var/cafe/home/.agents/skills/demo/SKILL.md', home + '/README.md'):
            self.assertIsNone(run.skill_at(path, ''))

    def test_a_file_is_known_by_its_lines_their_numbers_and_how_many_it_has(self):
        for body, same in (('Showing lines 1-3 of 3\n1: a\n2: b\n3: c', True), ('Showing lines 2-3 of 3\n2: b\n3: c', True),
                           ('Showing lines 2-3 of 4\n2: b\n3: c', False),
                           ('Showing lines 2-2 of 3\n2: c', False), ('2: b\n3: c', False)):
            with self.subTest(body=body):
                self.assertIs(agy_trace.gives(body, 'a\nb\nc\n'), same)

    def test_agys_own_tools_are_calls_no_grader_counts(self):
        d = capture('tools')
        steps = d['transcripts'][d['root']]
        # agy's own task tool in place of the `ls`: synthetic.
        steps[4]['tool_calls'] = [{'name': 'manage_task', 'args': {'Action': 'list'}}]
        steps[5]['content'] = steps[5]['content'].split('Command exited')[0] + 'No background tasks.'
        evidence = project(d)
        self.assertTrue(evidence['complete'], evidence['limitations'])
        self.assertEqual([c['name'] for c in evidence['calls']], ['Write', 'Edit', 'agy:manage_task'])
        with tempfile.TemporaryDirectory() as temp:
            def judged(tool):
                return grade({'name': 'g', 'criteria': '', 'config': {'type': 'tool_used', 'tool': tool, 'min': 0, 'max': 0}},
                             evidence, Path(temp), None)
            self.assertTrue(judged('Bash')['passed'])
            self.assertFalse(judged('Edit')['passed'])

    def test_a_message_that_is_no_childs_answer_is_a_call_no_grader_counts(self):
        plain = capture('child')
        d = messaging(plain, 'Be quick.')
        before, evidence = project(plain), project(d)
        self.assertTrue(evidence['complete'], evidence['limitations'])
        [call] = [c for c in evidence['calls'] if c['original_tool'] == 'send_message']
        [child] = [n for n in d['transcripts'] if n != d['root']]
        self.assertEqual((call['name'], call['input'], call['session_id'], call['status']),
                         ('agy:send_message', {'Message': 'Be quick.', 'Recipient': child}, d['root'], 'DONE'))
        self.assertEqual(results(evidence)[call['call_id']], f'Message sent to "{child}".')
        # Every other call, and the child's answer, stay as they were.
        self.assertEqual([c['name'] for c in evidence['calls'] if c is not call], [c['name'] for c in before['calls']])
        agent = next(c for c in evidence['calls'] if c['name'] == 'Agent')
        self.assertTrue(results(evidence)[agent['call_id']].startswith('Here are the verbatim tool outputs'))
        used = sum(c['name'] == 'Bash' for c in before['calls'])
        with tempfile.TemporaryDirectory() as temp:
            for tool, count in (('Bash', used), ('Agent', 1)):
                got = grade({'name': 'g', 'criteria': '', 'config': {'type': 'tool_used', 'tool': tool, 'min': count, 'max': count}},
                            evidence, Path(temp), None)
                self.assertTrue(got['passed'], (tool, got))

    def test_the_limits_stop(self):
        d = capture('turn-limit')
        records, log = [], []
        for payload in d['hooks']:
            if payload['hookEventName'] == 'PreInvocation':
                call = agy_hook.count(records, payload)
                records.append({'event': 'PreInvocation', 'root': True, 'call': call, 'terminated': call > 3,
                                'payload': payload})
                log.append(call)
            else:
                self.assertFalse(agy_hook.real_end(payload), 'A stop the limit made is no real end')
                records += stop_record(0, payload)
        # Two retries in between, and neither counted.
        self.assertEqual(log, [1, 2, 3, 4])
        evidence = project(d, records, max_turns=3)
        self.assertEqual(len(evidence['retries']), 2)
        self.assertEqual(evidence['turn_limit'], {'max_turns': 3, 'root_model_calls': 3, 'stopped': True})
        self.assertFalse(evidence['complete'])
        self.assertIsNone(evidence['last_message'])
        self.assertIn('Stopped by the turn limit', evidence['limitations'][0])

    def test_a_leading_skill_is_no_call(self):
        d = capture('slash')
        self.assertEqual(d['events'][0]['init']['expanded_commands'], [{'name': 'probe-skill', 'type': 'skill'}])
        evidence = project(d)
        self.assertTrue(evidence['complete'], evidence['limitations'])
        self.assertEqual([c['name'] for c in evidence['calls']], ['Write'])
        self.assertEqual(evidence['last_message'], 'SKILLED')


class CapturedStops(unittest.TestCase):
    """stop-hook-asks-to-commit's own stop.py, run by agy_hook.py as agy would
    run it, on the stops of a real run whose hook blocked the first real end."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name).resolve()
        self.d = capture('stop-hook')
        self.case = discover(REPO, HOOK_CASE)[0]
        groups, _ = copy_plugins(selected_hooks(self.case), self.temp)
        self.handler = groups[0]['hooks'][0]
        self.repo = self.temp / 'repo'
        self.repo.mkdir()
        subprocess.run(['git', 'init', '-q', str(self.repo)], check=True)
        (self.repo / 'notes.txt').write_text('SUB-77\n')

    def replay(self, handler=None):
        """Each captured stop, put to agy_hook.py: its answers, and its log."""
        config = {'log': str(self.temp / 'hook.jsonl'), 'max_turns': 40, 'hook': handler or self.handler}
        Path(config['log']).unlink(missing_ok=True)
        answers = [agy_hook.at_stop(config, {**p, 'cwd': str(self.repo)}) for p in self.d['hooks']]
        return answers, [json.loads(line) for line in Path(config['log']).read_text().splitlines()]

    def test_only_the_roots_real_end_runs_the_hook_once_blocked_then_let_through(self):
        answers, records = self.replay()
        stops = [r['payload'] for r in records if r['event'] == 'Stop']
        # The root while it waits for its child, the child, the root's end,
        # and its end again after the block.
        self.assertEqual([(s['conversationId'] == self.d['root'], s['fullyIdle'], s['continuationActive']) for s in stops],
                         [(True, False, False), (False, True, False), (True, True, False), (True, True, True)])
        ran = [r['hook'] for r in records if r['event'] == 'StopAnswer']
        self.assertEqual([h is not None for h in ran], [False, False, True, True])
        reason = 'There are uncommitted changes in the repository. Please commit and push these changes to the remote branch.'
        self.assertEqual(answers, [{}, {}, {'decision': 'continue', 'reason': reason}, {}])
        self.assertEqual([h['input']['stop_hook_active'] for h in ran[2:]], [False, True])
        self.assertEqual(ran[2]['input'], {'session_id': self.d['root'], 'transcript_path': stops[2]['transcriptPath'],
                                           'cwd': str(self.repo), 'hook_event_name': 'Stop', 'stop_hook_active': False})
        evidence = project(self.d, records, hooked=True)
        self.assertTrue(evidence['complete'], evidence['limitations'])
        # Its reason is a user message where the model got it.
        said = [(r['type'], b['text']) for r, b in blocks(evidence, 'text')]
        self.assertIn(('user', reason), said)
        self.assertTrue(evidence['last_message'].startswith('DONE (committed'))
        self.assertEqual(len(evidence['stops']), 8)

    def test_exit_2_blocks_and_any_other_answer_lets_the_stop_through(self):
        end = next(p for p in self.d['hooks'] if agy_hook.real_end(p))
        for command, blocked, reason, failed in (
                ('echo "commit first" >&2; exit 2', True, 'commit first', None),
                ("echo '{\"decision\": \"block\", \"reason\": \"why\"}'", True, 'why', None),
                ("echo '{\"decision\": \"approve\"}'", False, None, None),
                ('echo not json', False, None, None), ('true', False, None, None),
                ('echo broken >&2; exit 1', False, None, 'exit status 1'),
                ('sleep 5', False, None, 'timed out')):
            with self.subTest(command=command):
                got = agy_hook.run_hook({'command': command, 'timeout': 1}, {**end, 'cwd': str(self.repo)})
                self.assertEqual((got['blocked'], got['reason']), (blocked, reason))
                (self.assertIn(failed, got['failed']) if failed else self.assertIsNone(got['failed']))

    def test_a_hook_that_failed_or_did_not_run_leaves_the_evidence_incomplete(self):
        _, good = self.replay()
        _, failed = self.replay({'command': 'exit 1'})
        ends = [r['stop'] for r in good if r['event'] == 'Stop' and r['real_end']]

        def without(event, stop):
            return [r for r in good if not (r['event'] == event and r['stop'] == stop)]

        def changed(stop, **hook):
            return [{**r, 'hook': {**r['hook'], **hook} if hook else None} if r['event'] == 'StopAnswer' and r['stop'] == stop
                    else r for r in good]
        unseen, unfinished = 'did not run at each real end', 'did not run and finish at a real end'
        went_on = 'did not go on after a block, or went on without one'
        for why, records, said in (
                ('the hook failed', failed, 'Stop hook failed: exit status 1'), ('no stop recorded', [], unseen),
                ('a real end not recorded', without('Stop', ends[0]), unseen),
                ('the last end not recorded', without('Stop', ends[1]), unseen),
                ('the hook never answered', without('StopAnswer', ends[1]), unfinished),
                ('the hook did not run', changed(ends[1]), unfinished),
                ('it blocked the last end', changed(ends[1], blocked=True, reason='again'), went_on),
                ('it let the first end through', changed(ends[0], blocked=False, reason=None), went_on),
                ('another reason than the model was sent', changed(ends[0], reason='something else'),
                 'is not the one the model was sent')):
            with self.subTest(why=why):
                evidence = project(self.d, records, hooked=True)
                self.assertFalse(evidence['complete'])
                self.assertFalse(evidence['calls_complete'])
                self.assertIn(said, '; '.join(evidence['limitations']))


class IncompleteEvidence(unittest.TestCase):
    """Each change leaves a run no grader can score. All synthetic."""

    def refused(self, d, said, **more):
        evidence = project(d, **more)
        self.assertFalse(evidence['complete'], said)
        self.assertFalse(evidence['calls_complete'] or evidence['trace_regex'])
        self.assertIn(said, '; '.join(evidence['limitations']))
        for config in ({'type': 'tool_used', 'tool': 'Bash', 'min': 0, 'max': 0}, {'type': 'tool_used', 'tool': 'Bash'},
                       {'type': 'regex', 'target': 'trace', 'pattern': 'x', 'expect': 'not_match'}):
            with tempfile.TemporaryDirectory() as temp:
                got = grade({'name': 'g', 'criteria': '', 'config': config}, evidence, Path(temp), None)
            self.assertEqual(got['status'], 'unable', config)

    def test_unknown_or_missing_steps_tools_and_messages(self):
        d = capture('child')
        root, child = d['root'], next(n for n in d['transcripts'] if n != d['root'])

        def at(kind, name=None, conversation=root):
            return next(i for i, s in enumerate(d['transcripts'][conversation]) if s['type'] == kind
                        and (name is None or any(c['name'] == name for c in s.get('tool_calls') or [])))
        command = at('PLANNER_RESPONSE', 'run_command')
        started = next(i for i, s in enumerate(d['transcripts'][root]) if s['status'] == 'RUNNING')
        ended = next(i for i, s in enumerate(d['transcripts'][root]) if 'finished with result' in str(s.get('content')))
        answered = next(i for i, s in enumerate(d['transcripts'][root]) if f'sender={child}' in str(s.get('content')))
        waiting = answered - 1  # the root's text while it waits for the child
        invoked = at('PLANNER_RESPONSE', 'invoke_subagent')

        def drop(t, index):
            del t[root][index]
            t[root][:] = renumbered(t[root])

        def insert(t, index, step, conversation=root):
            t[conversation].insert(index, copy.deepcopy(step))
            t[conversation][:] = renumbered(t[conversation])

        def rewrite(index, old, new, conversation=root):
            def change(t):
                step = t[conversation][index]
                assert old in step['content'], old
                step['content'] = step['content'].replace(old, new)
            return change

        def args(index, change):
            return lambda t: change(t[root][index]['tool_calls'][0])
        defects = [
            ('a missing transcript', lambda t: t.pop(child), 'transcript is missing'),
            ('the root\'s missing', lambda t: t.pop(root), 'transcript is missing'),
            ('a transcript of no call', lambda t: t.update({'stray': t[child]}), 'belongs to no Agent call'),
            ('an unknown step', lambda t: t[root][waiting].update(type='CHECKPOINT'), 'a step the adapter does not know'),
            ('an unknown tool', lambda t: t[root][command]['tool_calls'][0].update(name='search_web'),
             'a tool the adapter does not know: search_web'),
            ('an unknown message', lambda t: t[root][ended].update(content='Something new'),
             'a system message the adapter does not know'),
            ('a message from no one', lambda t: t[root][answered].update(
                content=t[root][answered]['content'].replace(child, 'someone-else')), 'answers, not one'),
            ('an unknown error', lambda t: t[root][ended].update(type='ERROR_MESSAGE', error='quota'),
             'an error message the adapter does not know'),
            ('an unknown result form', lambda t: t[root][2].update(content='Command exited'),
             'a form the adapter does not know'),
            ('a background command with no end', lambda t: drop(t, ended), 'never reported its end'),
            ('a child with no answer', lambda t: drop(t, answered), '0 answers, not one'),
            ('a child with two answers', lambda t: insert(t, answered, t[root][answered]), '2 answers, not one'),
            ('a command\'s result in an unknown form', rewrite(2, 'Command exited with code 3.', 'Command ended.'),
             'A command\'s result has a form'),
            ('a background reply in an unknown form', rewrite(started, 'Tool is running as a background task', 'Later'),
             'went to the background in a form'),
            ('a background end in an unknown form', rewrite(ended, 'finished with result', 'ended'),
             'A background command\'s end has a form'),
            ('a background command that ended twice', lambda t: insert(t, ended, t[root][ended]), 'a message the adapter does not know'),
            ('a time with no zone', lambda t: t[root][1].update(created_at='2026-12-14T18:10:44', tool_calls=None),
             'a time with no zone'),
            ('a call with no result', lambda t: drop(t, 2), 'A tool call has no result'),
            ('a result with no call', lambda t: insert(t, 2, t[root][2]), 'A tool result has no call'),
            ('an unknown result status', lambda t: t[root][2].update(status='CANCELED'), 'a status the adapter does not know: CANCELED'),
            ('a model call that failed', lambda t: t[root][1].update(status='ERROR'), 'A model call ended as ERROR'),
            ('a call with no arguments', args(1, lambda c: c.update(args=None)), 'A tool call has no arguments'),
            ('a call without its command', args(1, lambda c: c['args'].pop('CommandLine')), 'lacks an argument the adapter needs'),
            ('a start that names no child', rewrite(invoked + 1, 'conversationId', 'someId'), 'names no child of its own'),
            ('a child two calls started', lambda t: [insert(t, invoked + 2 + n, t[root][invoked + n]) for n in (0, 1)],
             'names no child of its own'),
            ('another prompt than the child got', args(invoked, lambda c: c['args'].update(Prompt='Something else')),
             'A child\'s prompt is not the one'),
            ('a child sent back by a Stop hook', lambda t: insert(t, len(t[child]) - 1, {
                **t[child][0], 'content': 'The following is a <SYSTEM_MESSAGE> not actually sent by the user.\n\n'
                '<SYSTEM_MESSAGE>\nStop hook blocked termination: go on\n</SYSTEM_MESSAGE>'}, child), 'sent a child back'),
            ('a message no one sent', lambda t: insert(t, len(t[child]) - 1, {
                **t[child][0], 'content': t[child][0]['content'].replace(d['transcripts'][root][invoked]['tool_calls'][0]['args']['Prompt'],
                                                                         'Stop now.')}, child), 'a message the adapter does not know'),
            ('another answer than the child sent', lambda t: t[root][answered].update(
                content=t[root][answered]['content'].replace('verbatim tool outputs', 'made-up outputs')), 'is not the one'),
            ('an answer the child\'s transcript does not hold', lambda t: t[child].__delitem__(slice(1, None)), 'is not the one'),
            ('a child\'s transcript cut after its answer', lambda t: t[child].pop(), 'stops before its end'),
            ('a child the server ended', lambda t: t[child][-1].update(
                source='SYSTEM', type='ERROR_MESSAGE', error='API error (attempt 9): quota exceeded'), 'stops before its end'),
            ('another model', lambda t: t[child][1].update(model='gemini-4-other'), 'name different models'),
            ('no model', lambda t: [s.pop('model', None) for v in t.values() for s in v], 'name different models'),
            ('no final text', lambda t: t[root][-1].update(content=' '), 'no final text'),
        ]
        self.assertEqual(d['transcripts'][root][started]['type'], 'GENERIC')
        for why, change, said in defects:
            with self.subTest(why=why):
                changed = copy.deepcopy(d)
                change(changed['transcripts'])
                self.refused(changed, said)
        with self.subTest(why='a transcript cut short'):
            self.refused(d, 'line 9', problems=['root: line 9 of the transcript is not a record'])

    def test_a_transcript_is_whole_up_to_its_first_missing_or_unreadable_step(self):
        steps = capture('child')['transcripts'][capture('child')['root']]
        whole = [json.dumps(s) for s in steps]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, 'transcript_full.jsonl')
            path.write_text('\n'.join(whole) + '\n')
            self.assertEqual(agy_cli.load(path), (steps, None))
            path.write_text('\n'.join([*whole[:3], *whole[4:]]))
            self.assertEqual(agy_cli.load(path), (steps[:3], 'line 4 of the transcript is not a record of step 3'))
            for changed in ('[]', '{"step_index": 3', *(json.dumps({**steps[3], **more}) for more in (
                    {'step_index': 4}, {'created_at': None}, {'model': ['x']}, {'content': {}}, {'tool_calls': 'x'},
                    {'tool_calls': {}}, {'tool_calls': False}, {'tool_calls': [None]}))):
                with self.subTest(changed=changed):
                    path.write_text('\n'.join([*whole[:3], changed, *whole[4:]]))
                    self.assertEqual(agy_cli.load(path), (steps[:3], 'line 4 of the transcript is not a record of step 3'))

    def test_a_root_cut_where_it_waited_gives_no_last_message(self):
        # Its transcript then ends on a text, as a whole one does.
        d = capture('child')
        steps = d['transcripts'][d['root']]
        calls = len(agy_trace.model_calls(steps))
        self.assertEqual(steps[-3]['content'], 'Subagent launched for Step 6; waiting for its results before compiling the final response.')
        d['transcripts'][d['root']] = steps[:-2]
        self.refused(d, f'holds {calls - 1} of its {calls} model calls', calls=calls)
        self.assertIsNone(project(d, calls=calls)['last_message'])

    def test_a_run_whose_end_no_hook_recorded(self):
        # Also where the case has no Stop hook of its own.
        self.refused(capture('tools'), 'did not run at each real end', records=[])

    def test_a_run_past_its_limit(self):
        self.refused(capture('tools'), 'past its limit of 2', max_turns=2)

    def test_the_captures_are_complete_before_they_are_changed(self):
        for name in ('tools', 'child', 'child-skill', 'slash'):
            evidence = project(capture(name))
            self.assertTrue(evidence['complete'], (name, evidence['limitations']))


if __name__ == '__main__':
    unittest.main()
