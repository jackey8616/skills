"""Codex app-server execution with actual Skill and fresh-thread Agent tools."""
import json
import os
import secrets
from pathlib import Path
import shutil
import tempfile
import threading
import time

from . import outcome
from .app_server import AppServer, ProtocolError
from .app_trace import CLAUDE_TOOLS, transform
from .core import front, summarize_run, unavailable
from .turn_limit import TurnLimit
from .evidence import grade
from .files import snapshot, created
from .judge import CodexJudge, profile
from .process import run
from .plugin_hooks import selected_hooks, install as install_hooks, verify_copies
from .usage import codex_usage


ROLE = ('This evaluation provides Agent and Skill tools. Use Agent for delegation: '
        'it starts a fresh Codex thread with only the supplied prompt. Use Skill when '
        'invoking a named skill: it returns that selected skill\'s instructions and base '
        'directory. Delegate only through Agent, never through the collaboration '
        'tools such as spawn_agent: this evaluation cannot record what they delegate. '
        'Tool transport differences do not change the task.')
WORKER = (' You are the delegated worker receiving an Agent task. Perform the supplied '
          'task yourself. Your prompt is already a delegated task, not a request to '
          'choose a workflow. Invoke a skill only when this prompt explicitly names '
          'that skill. Do not re-delegate this same assignment.')
# A complete rate run has no skill and no Skill tool, so its instructions name
# neither: the Agent tool alone, where the case allows it, else nothing.
COMPLETE_ROLE = ('This evaluation provides an Agent tool. Use Agent for delegation: '
                 'it starts a fresh Codex thread with only the supplied prompt. Delegate only '
                 'through Agent, never through the collaboration tools such as spawn_agent: '
                 'this evaluation cannot record what they delegate. '
                 'Tool transport differences do not change the task.')
COMPLETE_WORKER = (' You are the delegated worker receiving an Agent task. Perform the supplied '
                   'task yourself. Do not re-delegate this same assignment.')


def instructions(complete, allow_agent):
    """The developer instructions of a run's root thread and of an Agent
    child's, or None for a complete rate run with no tool to describe."""
    if not complete:
        return ROLE, ROLE + WORKER
    if not allow_agent:
        return None, None
    return COMPLETE_ROLE, COMPLETE_ROLE + COMPLETE_WORKER


def selected_skills(case):
    """Resolve the selected plugin's skills, including the test-only reviewer."""
    result = {}
    for plugin in case['plugins']:
        if (plugin / 'SKILL.md').is_file():
            paths = [plugin]
        else:
            metadata = json.loads((plugin / '.claude-plugin/plugin.json').read_text())
            if set(metadata) - {'name', 'version', 'description'}:
                raise ValueError('Explicit plugin component paths are not supported by app-server adapter')
            paths = sorted(p.parent for p in (plugin / 'skills').glob('*/SKILL.md'))
            if not paths and not (plugin / 'hooks/hooks.json').is_file():
                raise ValueError('Selected plugin contains no skills')
        for path in paths:
            name = front(path / 'SKILL.md')[0].get('name', path.name)
            if name in result or not isinstance(name, str) or '/' in name or name in ('.', '..'):
                raise ValueError('Ambiguous or invalid selected skill name')
            result[name] = path
    selected_hooks(case)
    return result


# The permission profile a complete rate run without the skill runs under,
# root thread and Agent threads alike: Codex's own workspace profile, with
# every place a copy of a skill is known to lie denied to every tool call and
# each command it starts. thread/start drops a profile sent beside `sandbox`,
# so such a run sends none.
PROFILE = 'eval-without-skill'

REPO = Path(__file__).resolve().parents[2]


def skill_names(case):
    """Every name a case's skill goes by: each name selected_skills gives
    it, the directory it sits in, and each of the case's plugins' directory."""
    names = set()
    for name, path in selected_skills(case).items():
        names |= {name, path.name}
    return names | {plugin.name for plugin in case['plugins']}


def denied(case, output, auth_home):
    """The directories a run without the skill may not read, each a place a
    copy of a skill is known to lie:

    1. every run's copies and logs: the evaluators' output, under $TMPDIR and
       /tmp, and this run's own evaluator output, `output`'s parent, whatever
       side or case they ran, each run's private CODEX_HOME
       (skills-app-auth-*) among them, and review-loop's run directories,
       under $REVIEW_LOOP_HOME, $TMPDIR/review-loop and /tmp/review-loop;
    2. the skills installed for the evaluator's own user: ~/.agents/skills,
       the skills/ of its CODEX_HOME, and the skills/ and plugins/ of
       ~/.claude and $CLAUDE_CONFIG_DIR;
    3. each of the case's skills and plugins in the checkout, whole, tests/
       included, each such skill's copy in plugin/skills/, and for a suite's
       case, its suite's folder, whole.

    The fourth, the places Codex itself finds skills in, is checked by
    skills/list before the prompt goes (case_skills_listed).

    Only places that exist, each as given and through any link, and none
    that another already holds: the sandbox mounts each deny, and can't for
    a path missing under a directory it already denies. A place that
    doesn't exist holds no copy to read, but for $REVIEW_LOOP_HOME, where a
    run with the skill, or the user's own review-loop session, can make a
    run directory while this run goes on: it is made first, so it exists
    to deny."""
    tmp = os.environ.get('TMPDIR')
    if os.environ.get('REVIEW_LOOP_HOME'):
        os.makedirs(os.environ['REVIEW_LOOP_HOME'], exist_ok=True)
    places = [tmp, '/tmp', output.parent,
              os.environ.get('REVIEW_LOOP_HOME'), tmp and Path(tmp, 'review-loop'), '/tmp/review-loop',
              Path.home() / '.agents/skills', auth_home / 'skills',
              *(Path(config, d) for config in (Path.home() / '.claude', os.environ.get('CLAUDE_CONFIG_DIR')) if config
                for d in ('skills', 'plugins')),
              *selected_skills(case).values(), *case['plugins'],
              *(REPO / 'plugin/skills' / path.name for path in selected_skills(case).values()),
              *([case['skill']] if case.get('suite') else [])]
    found = []
    for place in places:
        if not place or not os.path.exists(place):
            continue
        # As given and as the sandbox sees it, through any link.
        for path in (os.path.abspath(place), os.path.realpath(place)):
            if path not in found:
                found.append(path)
    return [p for p in found if not any(o != p and Path(p).is_relative_to(o) for o in found)]


def permissions(denies, grants):
    """A thread/start config's permission profile: the denies, and the
    run's own private directories under them written to as before."""
    filesystem = {path: 'deny' for path in denies}
    filesystem.update({str(path): 'write' for path in grants})
    return {'default_permissions': PROFILE,
            'permissions': {PROFILE: {'extends': ':workspace', 'filesystem': filesystem}}}


def case_skills_listed(listed, names, system):
    """The skills Codex's skills/list found that are the case's, by name or
    by the directory they sit in; Codex's own system skills, under
    `system`, never are."""
    if not isinstance(listed, dict) or not isinstance(listed.get('data'), list):
        raise ProtocolError('skills/list returned no list of skills')
    found = []
    for entry in listed['data']:
        for skill in entry.get('skills') or []:
            path = Path(skill.get('path') or '')
            if Path(os.path.realpath(path)).is_relative_to(os.path.realpath(system)):
                continue
            if skill.get('name') in names or path.parent.name in names:
                found.append(f"{skill.get('name')} at {path}")
    return found


def others_listed(listed, names, system):
    """The skills Codex's skills/list found beyond the case's own, by name,
    and Codex's own system skills, under `system`."""
    if not isinstance(listed, dict) or not isinstance(listed.get('data'), list):
        raise ProtocolError('skills/list returned no list of skills')
    found = []
    for entry in listed['data']:
        for skill in entry.get('skills') or []:
            path = Path(skill.get('path') or '')
            if Path(os.path.realpath(path)).is_relative_to(os.path.realpath(system)):
                continue
            if skill.get('name') not in names:
                found.append(f"{skill.get('name')} at {path}")
    return found


def as_sent(prompt, names):
    """A turn as Codex is sent it: a leading /<name> for one of `names`, the
    case's skills, as $<name>."""
    for name in names:
        if prompt == '/' + name or prompt.startswith('/' + name + ' ') or prompt.startswith('/' + name + '\n'):
            return '$' + prompt[1:]
    return prompt


def unsupported_graders(case):
    """Why a grader can't be evaluated from app-server evidence; none for
    the grader types and tools this profile records completely."""
    reasons = []
    for g in case['graders']:
        cfg = g['config']
        if cfg.get('type') not in ('regex', 'tool_used', 'llm', 'file_exists'):
            reasons.append(f"{g['name']}: grader type {cfg.get('type')} is not implemented")
        elif cfg['type'] == 'tool_used' and cfg.get('tool') not in CLAUDE_TOOLS:
            reasons.append(f"{g['name']}: app-server records no {cfg.get('tool')} calls")
    return reasons


def tools_for(skills, allow_agent, complete=False):
    """The dynamic tools a run is given: Skill, but in a complete rate run,
    which has no skill, and Agent where the case allows it."""
    specs = [] if complete else [{'type': 'function', 'name': 'Skill',
              'description': 'Invoke a selected skill by loading its instructions. Available: ' + ', '.join(skills),
              'inputSchema': {'type': 'object', 'properties': {'skill': {'type': 'string'}, 'args': {'type': 'string'}},
                              'required': ['skill'], 'additionalProperties': False}}]
    if allow_agent:
        specs.append({'type': 'function', 'name': 'Agent',
            'description': 'Delegate a task to a fresh Codex thread. It receives only the prompt, shares this project, and returns its final answer. Waits until it finishes.',
            'inputSchema': {'type': 'object', 'properties': {'prompt': {'type': 'string'},
                'description': {'type': 'string'}, 'subagent_type': {'type': 'string'}},
                'required': ['prompt'], 'additionalProperties': False}})
    return specs


def unable_run(case, complete, reason, **fields):
    """A run that couldn't be judged: every grader unable, or, in a complete
    rate run, either side, its outcome."""
    if complete:
        return {'status': 'unable', 'reason': reason, 'outcome': outcome.unable(reason), **fields}
    return summarize_run([unavailable(g, 'execution', reason) for g in case['graders']]) | fields


def one_run(case, repo, output, repetition, model, complete=False, side=None):
    """The case's run `repetition`, from 1, through the app-server, every
    file it writes under output/run-<repetition>, output being the case's
    directory, or its side's.

    The follow rate (complete False): with the case's skills and hooks
    installed, sent its prompt, graded by its graders, an llm grader by
    Codex on its pinned judge model, after its agent ends. The complete rate
    (complete True), on either of the case's sides, with a private home as
    well as a private CODEX_HOME, so nothing installed on the machine is
    within reach, no grader run, and its outcome check run on a copy of the
    run's final tree, with the run's last message: without the skill (side
    'without', the default), no skill, no hook and no Skill tool, sent the
    case's baseline-prompt.md; with the skill (side 'with'), the case's
    skills and hooks installed and the Skill tool, sent its prompt as the
    follow rate sends it."""
    if complete and side is None:
        side = 'without'
    if side is not None and (not complete or side not in ('without', 'with')):
        raise ValueError(f'No complete rate side {side!r}')
    # Whether the run has the case's skills and hooks: the follow rate's, and
    # the complete rate's with the skill.
    skilled = side != 'without'
    try:
        selected = selected_skills(case) if skilled else {}
        if complete and not (case.get('post_check') and case.get('baseline_prompt')):
            raise ValueError('The complete rate runs only a case with an outcome check and a baseline prompt')
        if set(case['settings']) - {'tags', 'max_turns', 'timeout_seconds', 'allowed_tools'}:
            raise ValueError('Unsupported execution settings')
        if set(case['meta'].get('context', {})) - {'scaffold_script'}:
            raise ValueError('Unsupported context settings')
    except (ValueError, OSError) as exc:
        return unable_run(case, complete, str(exc))
    root = output / f'run-{repetition}'
    project = (root / 'project').resolve(); project.mkdir(parents=True)
    actual_model = None
    # A suite's case with the skills: every turn, prompt.md's then its turns/,
    # on the root thread, each named in its record.
    multi = bool(case.get('suite')) and skilled
    turns = []
    started_at = time.monotonic()
    try:
        script = case['meta'].get('context', {}).get('scaffold_script')
        if script:
            # From a copy of the case with no outcome check in it: the
            # scaffold never sees a post-check* file.
            source = root / 'source' / 'evals' / case['path'].name
            shutil.copytree(case['path'], source, ignore=outcome.hidden)
            # Some cases source tests/fixture/build.sh via ../.. . Keep
            # that layout, without copying other cases or outcome checks.
            fixture = case['path'].parents[1] / 'fixture'
            if fixture.is_dir():
                shutil.copytree(fixture, root / 'source' / 'fixture', ignore=outcome.hidden)
            scaffold = run(['bash', str(source / script)], project, root / 'scaffold', 120)
            if scaffold['returncode'] or scaffold['timeout']:
                raise ValueError('Scaffold failed; see scaffold logs')
        # Skill installation is harness state, not a task working-tree edit.
        installed = (root / 'skills').resolve(); installed.mkdir(parents=True, exist_ok=True)
        for name, path in selected.items():
            shutil.copytree(path, installed / name, ignore=shutil.ignore_patterns('tests'))
        before = snapshot(project)
        (root / 'files-before.json').write_text(json.dumps(before, indent=2) + '\n')
        links, depths, state_lock = [], {}, threading.Lock()
        allocated_threads = 1
        denies = denied(case, output, Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex')))) \
            if not skilled else []
        codex = shutil.which('codex')
        if codex and any(Path(os.path.realpath(codex)).is_relative_to(d) for d in denies):
            raise ValueError(f'Codex at {os.path.realpath(codex)} lies where a run without the skill is denied; '
                             'install it outside $TMPDIR and /tmp')
        with tempfile.TemporaryDirectory(prefix='skills-app-auth-') as private:
            private_skills = Path(private) / 'skills'; private_skills.mkdir()
            for name in selected:
                (private_skills / name).symlink_to((installed / name).resolve(), target_is_directory=True)
            hook_plan = install_hooks(selected_hooks(case) if skilled else [], root, Path(private))
            auth_home = Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex')))
            if (auth_home / 'auth.json').is_file():
                shutil.copyfile(auth_home / 'auth.json', Path(private) / 'auth.json')
                (Path(private) / 'auth.json').chmod(0o600)
            disabled = [{'path': str(path), 'enabled': False}
                for parent in (Path.home() / '.agents/skills', auth_home / 'skills')
                for path in parent.glob('*/SKILL.md')]
            env = {k: v for k, v in os.environ.items() if not k.startswith('CODEX_')}
            env['CODEX_HOME'] = private
            if complete:
                # Nothing of the machine's: no ~/.agents/skills, no user config.
                home = Path(private) / 'home'; home.mkdir()
                env['HOME'] = str(home)
            if denies:
                # $TMPDIR and /tmp are denied: the run's own temp directory.
                scratch = (root / 'tmp').resolve(); scratch.mkdir()
                env['TMPDIR'] = str(scratch)
            delivery_token = secrets.token_hex(32)
            env['DISTILL_LOOP_CAPTURE_TOKEN'] = delivery_token
            allow_agent = 'Agent' in case['settings'].get('allowed_tools', [])
            specs = tools_for(selected, allow_agent, not skilled)
            root_role, child_role = instructions(not skilled, allow_agent)
            params = {'cwd': str(project), 'approvalPolicy': 'never', 'sandbox': 'workspace-write',
                'dynamicTools': specs, 'config': {'skills.config': disabled, 'features.multi_agent': False,
                    'features.apps': False,
                    'features.hooks': bool(hook_plan), 'bypass_hook_trust': bool(hook_plan),
                    'web_search': 'disabled'}}
            if denies:
                # The profile, which `sandbox` would drop, and which an
                # Agent thread's config, made from this one, keeps.
                del params['sandbox']
                params['config'].update(permissions(denies, [home, scratch]))
            if root_role:
                params['developerInstructions'] = root_role
            if model:
                params['model'] = model

            def handler(request):
                nonlocal allocated_threads
                arguments = request['arguments']
                if request['tool'] == 'Skill':
                    name = arguments['skill'].split(':')[-1]
                    if name not in selected:
                        return {'success': False, 'contentItems': [{'type': 'inputText', 'text': 'Skill unavailable: ' + name}]}
                    path = installed / name
                    text = ('Base directory for this skill: ' + str(path) + '\n\n' +
                            (path / 'SKILL.md').read_text() + '\n\nArguments: ' + arguments.get('args', ''))
                elif request['tool'] == 'Agent' and any(s['name'] == 'Agent' for s in specs):
                    with state_lock:
                        depth = depths.get(request['threadId'])
                        if depth is None or depth >= 4 or allocated_threads >= 32:
                            raise ProtocolError('Delegation exceeds the adapter depth/thread limit')
                        allocated_threads += 1
                    # A delegated task must not implicitly restart the
                    # delegating skill. Explicit Skill calls remain available
                    # (for example, the reviewer's named review skill).
                    child_params = {**params, 'developerInstructions': child_role,
                        'config': {**params['config'], 'features.hooks': False,
                            'bypass_hook_trust': False, 'skills.config': disabled + [
                            {'path': str(installed / name / 'SKILL.md'), 'enabled': False}
                            for name in selected]}}
                    child = server.start_thread(child_params)['thread']['id']
                    with state_lock:
                        depths[child] = depth + 1
                        links.append({'parent': request['threadId'], 'call_id': request['callId'],
                                      'child': child, 'prompt': arguments['prompt']})
                        (root / 'links.json').write_text(json.dumps(links, indent=2) + '\n')
                    turn = server.turn(child, arguments['prompt'])
                    with server.condition:
                        answers = [p['item']['text'] for method, p in server.notifications
                            if method == 'item/completed' and p.get('threadId') == child
                            and p.get('turnId') == turn['id'] and p['item']['type'] == 'agentMessage'
                            and p['item'].get('phase') == 'final_answer'
                            and p['item'].get('delivery') != 'async']
                    if len(answers) != 1:
                        raise ProtocolError('No unique child final answer')
                    text = answers[0]
                else:
                    raise ProtocolError('Unexpected dynamic tool: ' + request['tool'])
                return {'success': True, 'contentItems': [{'type': 'inputText', 'text': text}]}

            argv = ['codex', 'app-server', '--stdio', '-c', 'features.executed_tool_call_metadata=true',
                    '-c', 'features.multi_agent=false', '-c', 'features.apps=false']
            try:
                with AppServer(argv, project, root / 'transport', env,
                               case['settings'].get('timeout_seconds', 600), handler) as server:
                    server.initialize()
                    started = server.start_thread(params)
                    root_id = started['thread']['id']; depths[root_id] = 0
                    actual_model = started['model']
                    (root / 'root.json').write_text(json.dumps(started, indent=2) + '\n')
                    (root / 'links.json').write_text('[]\n')
                    if hook_plan:
                        server.request('hooks/list', {'threadId': root_id})
                    if not skilled:
                        # Path 4: no place Codex looks for skills holds one of the case's.
                        listed = server.request('skills/list', {'cwds': [str(project)], 'forceReload': True})
                        (root / 'skills-list.json').write_text(json.dumps(listed, indent=2) + '\n')
                        found = case_skills_listed(listed, skill_names(case), Path(private) / 'skills/.system')
                        if found:
                            raise ValueError('Codex lists the case\'s skills for a run without the skill: '
                                             + '; '.join(found))
                    max_turns = case['settings'].get('max_turns', 20)
                    if multi:
                        prompts = [case['prompt'], *(t['text'] for t in case['turns'])]
                        for number, prompt in enumerate(prompts, 1):
                            # Before each turn: no skill beyond the case's, and
                            # Codex's own, has come within reach.
                            listed = server.request('skills/list', {'cwds': [str(project)], 'forceReload': True})
                            (root / f'skills-list-{number}.json').write_text(json.dumps(listed, indent=2) + '\n')
                            found = others_listed(listed, set(selected), Path(private) / 'skills/.system')
                            if found:
                                raise ValueError(f'Codex lists a skill beyond the case\'s before turn {number}: '
                                                 + '; '.join(found))
                            prompt = as_sent(prompt, selected)
                            sent = root / f'prompt-{number}.txt'
                            sent.write_text(prompt)
                            turns.append({'prompt': str(sent), 'turn': None})
                            # The case's max_turns is each turn's, as each
                            # Claude Code turn gets --max-turns; a turn
                            # stopped there ends the run, later turns unsent.
                            limit = TurnLimit(root_id, max_turns)
                            completed = server.turn(root_id, prompt, limit=limit)
                            turns[-1]['turn'] = completed.get('id')
                            if limit.due:
                                break
                    else:
                        prompt = case['prompt']
                        invocation = '/' + case['skill'].name
                        if not skilled:
                            prompt = case['baseline_prompt']
                        elif prompt == invocation or prompt.startswith(invocation + ' '):
                            prompt = '$' + prompt[1:]
                        (root / 'prompt.txt').write_text(prompt)
                        # The case's max_turns, kept while the run goes: the root
                        # turn is interrupted once its Nth response's calls end.
                        server.turn(root_id, prompt, limit=TurnLimit(root_id, max_turns))
            finally:
                for i, path in enumerate(sorted(Path(private).glob('sessions/**/*.jsonl'))):
                    shutil.copyfile(path, root / f'rollout-{i}.jsonl')
        process = json.loads((root / 'transport/process.json').read_text())
        verify_copies(hook_plan, selected_hooks(case) if skilled else [])
        wire = [json.loads(line) for line in (root / 'transport/wire.jsonl').read_text().splitlines()]
        stdout = [json.loads(line) for line in (root / 'transport/stdout').read_text().splitlines()]
        evidence = transform(wire, root_id, links, process, project, stdout, hook_plan)
        # A suite case's max_turns is each turn's: only the last turn sent can
        # have stopped, so its limit is the run's.
        limits = [TurnLimit.replay(wire, root_id, max_turns, t['turn']) for t in turns] if multi else []
        if (any(l.responses > max_turns for l in limits) if multi
                else evidence.get('root_model_calls', 0) > max_turns):
            evidence['complete'] = evidence['calls_complete'] = False
            evidence['limitations'].append('Captured root model-call count exceeds the original max_turns')
        limit = limits[-1] if limits else TurnLimit.replay(wire, root_id, max_turns)
        evidence['turn_limit'] = limit.judged()
        stopped = late = None
        if limit.due:
            # Stopped at the limit: no last message, as a Claude Code run that
            # ends at --max-turns has none, whatever a later response said.
            stopped = (f'Stopped at max_turns: {f"turn {len(turns)}" if multi else "the run"} reached its '
                       f'{max_turns} root model responses, the case\'s max_turns, and the evaluator '
                       'interrupted it there' + (', sending no later turn' if multi and len(turns) < len(case['turns']) + 1 else ''))
            evidence['last_message'] = None
            evidence.pop('final_provenance', None)
            evidence['complete'] = False
            evidence['limitations'].append(stopped)
            if limit.late:
                late = (f'A tool call after max_turns ({max_turns}) started before the run stopped: '
                        + '; '.join(f"{op['type']} {op['operation']}" for op in limit.late))
                evidence['limitations'].append(late)
        after = snapshot(project)
        (root / 'files-after.json').write_text(json.dumps(after, indent=2) + '\n')
        evidence['created_files'] = created(before, after)
        record = {'execution_model': actual_model, 'evidence_path': str(root / 'evidence.json'),
                  'duration_seconds': None, 'usage': codex_usage(wire),
                  'transport': str(root / 'transport'), 'runtime': 'app-server',
                  **({'turns': turns} if multi else {})}
        if complete:
            (root / 'evidence.json').write_text(json.dumps(evidence, indent=2) + '\n')
            if late:
                # As a timed-out run: unable, with no outcome status.
                record['duration_seconds'] = round(time.monotonic() - started_at, 3)
                return {'status': 'unable', 'reason': late, 'outcome': outcome.unable(late), **record}
            checked = outcome.check(project, case['post_check'], root / 'outcome', evidence.get('last_message'))
            record['duration_seconds'] = round(time.monotonic() - started_at, 3)
            return {'status': checked['status'], 'outcome': checked, **record}
        if stopped:
            # A follow-rate run stopped at the limit is unable, as one over it was.
            (root / 'evidence.json').write_text(json.dumps(evidence, indent=2) + '\n')
            reason = late or stopped
            record['duration_seconds'] = round(time.monotonic() - started_at, 3)
            return (summarize_run([unavailable(g, 'execution', reason) for g in case['graders']], reason) |
                    record | {'model_turns': evidence.get('model_calls'),
                              'root_model_turns': evidence.get('root_model_calls')})
        evidence['delivery_capture_token'] = delivery_token
        evidence['delivery_capture_root'] = str(project)
        from .delivery import attach
        attach(case, evidence, project)
        (root / 'evidence.json').write_text(json.dumps(evidence, indent=2) + '\n')
        judgments = [grade(g, evidence, project, CodexJudge(root / 'judges' / g['name'])) for g in case['graders']]
        return (summarize_run(judgments, None if evidence['complete'] else '; '.join(evidence['limitations'])) |
            {'execution_model': actual_model, 'evidence_path': str(root / 'evidence.json'),
             'duration_seconds': round(time.monotonic() - started_at, 3), 'usage': codex_usage(wire),
             'transport': str(root / 'transport'), 'runtime': 'app-server', 'model_turns': evidence.get('model_calls'),
             'root_model_turns': evidence.get('root_model_calls')})
    except (ValueError, OSError, ProtocolError) as exc:
        return unable_run(case, complete, str(exc), execution_model=actual_model, runtime='app-server',
                          transport=str(root / 'transport'),
                          duration_seconds=round(time.monotonic() - started_at, 3), usage=None,
                          **({'turns': turns} if multi else {}))


def fields(runs, complete=False):
    """A case's record's fields beside its runs, or its side's: each run's
    execution model, in run order, the follow rate's judge (none in the
    complete rate) and the runtime."""
    return {'execution_model': [r.get('execution_model') for r in runs],
            'judge': None if complete else profile('codex'), 'runtime': 'app-server'}
