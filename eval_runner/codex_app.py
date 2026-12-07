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
from .core import front, indicator, summarize_arm, summarize_run, unavailable, with_only
from .evidence import grade
from .files import snapshot, created
from .judge import CLIJudge, CodexJudge, PROFILE, profile
from .pins import CODEX_JUDGE_MODEL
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


def tools_for(skills, allow_agent):
    specs = [{'type': 'function', 'name': 'Skill',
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


def execute(case, repo, output, repetitions, model, judge, judge_transport='api', scoring='native',
            ablation='none', arm='with'):
    """Run the case `repetitions` times. arm `without` is the baseline of
    --ablation with-without: what `claude plugin eval` leaves out of its
    no-plugin arm, it leaves out too, every skill and hook of the case's
    plugins, and sends the case's baseline prompt, the user's request in plain
    words, in place of its prompt; a with-only grader is kept as an indicator,
    outside the score. A case with an outcome check has it run on a copy of
    each run's final tree, with the run's last message, in either arm."""
    judge_profile = {**profile(judge_transport, scoring), 'requested_model': judge}
    no_skill = arm == 'without'
    if arm not in ('with', 'without') or (no_skill and ablation != 'with-without'):
        raise ValueError('The without arm runs only under --ablation with-without')
    try:
        selected = selected_skills(case)
        if no_skill:
            selected = {}
        if judge not in (('codex', CODEX_JUDGE_MODEL) if judge_transport == 'codex'
                         else ('haiku', PROFILE['model']) if scoring == 'native' else ('opus', judge_profile['model'])):
            raise ValueError('Judge model override does not match the selected scoring profile')
        if set(case['settings']) - {'tags', 'max_turns', 'timeout_seconds', 'allowed_tools'}:
            raise ValueError('Unsupported execution settings')
        if set(case['meta'].get('context', {})) - {'scaffold_script'}:
            raise ValueError('Unsupported context settings')
    except (ValueError, OSError) as exc:
        return {'runs': [summarize_run([unavailable(g, 'execution', str(exc)) for g in case['graders']])
                         | {'outcome': outcome.unable(str(exc)) if case.get('post_check') else None}
                         for _ in range(repetitions)], 'execution_model': [None] * repetitions, 'judge': judge_profile}
    results, models = [], []
    for repetition in range(1, repetitions + 1):
        root = output / f'run-{repetition}'
        project = (root / 'project').resolve(); project.mkdir(parents=True)
        actual_model = None
        started_at = time.monotonic()
        try:
            script = case['meta'].get('context', {}).get('scaffold_script')
            if script:
                scaffold = run(['bash', str(case['path'] / script)], project, root / 'scaffold', 120)
                if scaffold['returncode'] or scaffold['timeout']:
                    raise ValueError('Scaffold failed; see scaffold logs')
            # Skill installation is harness state, not a task working-tree edit.
            installed = (root / 'skills').resolve(); installed.mkdir(parents=True, exist_ok=True)
            for name, path in selected.items():
                shutil.copytree(path, installed / name, ignore=shutil.ignore_patterns('tests'))
            before = snapshot(project)
            if scoring == 'evidence-v2':
                from .collector import capture
                baseline = capture(project)
                (root / 'collector-before.json').write_text(json.dumps(baseline, indent=2) + '\n')
            (root / 'files-before.json').write_text(json.dumps(before, indent=2) + '\n')
            links, depths, state_lock = [], {}, threading.Lock()
            allocated_threads = 1
            with tempfile.TemporaryDirectory(prefix='skills-app-auth-') as private:
                private_skills = Path(private) / 'skills'; private_skills.mkdir()
                for name in selected:
                    (private_skills / name).symlink_to((installed / name).resolve(), target_is_directory=True)
                hook_plan = install_hooks([] if no_skill else selected_hooks(case), root, Path(private))
                auth_home = Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex')))
                if (auth_home / 'auth.json').is_file():
                    shutil.copyfile(auth_home / 'auth.json', Path(private) / 'auth.json')
                    (Path(private) / 'auth.json').chmod(0o600)
                disabled = [{'path': str(path), 'enabled': False}
                    for parent in (Path.home() / '.agents/skills', auth_home / 'skills')
                    for path in parent.glob('*/SKILL.md')]
                env = {k: v for k, v in os.environ.items() if not k.startswith('CODEX_')}
                env['CODEX_HOME'] = private
                delivery_token = secrets.token_hex(32)
                env['DISTILL_LOOP_CAPTURE_TOKEN'] = delivery_token
                specs = tools_for(selected, 'Agent' in case['settings'].get('allowed_tools', []))
                params = {'cwd': str(project), 'approvalPolicy': 'never', 'sandbox': 'workspace-write',
                    'dynamicTools': specs, 'config': {'skills.config': disabled, 'features.multi_agent': False,
                        'features.apps': False,
                        'features.hooks': bool(hook_plan), 'bypass_hook_trust': bool(hook_plan),
                        'web_search': 'disabled'}, 'developerInstructions': ROLE}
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
                        child_params = {**params, 'developerInstructions': ROLE + WORKER,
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
                        prompt = case['prompt']
                        invocation = '/' + case['skill'].name
                        if no_skill and case.get('baseline_prompt'):
                            prompt = case['baseline_prompt']
                        elif prompt == invocation or prompt.startswith(invocation + ' '):
                            prompt = '$' + prompt[1:]
                        (root / 'prompt.txt').write_text(prompt)
                        server.turn(root_id, prompt)
                finally:
                    for i, path in enumerate(sorted(Path(private).glob('sessions/**/*.jsonl'))):
                        shutil.copyfile(path, root / f'rollout-{i}.jsonl')
            process = json.loads((root / 'transport/process.json').read_text())
            verify_copies(hook_plan, [] if no_skill else selected_hooks(case))
            wire = [json.loads(line) for line in (root / 'transport/wire.jsonl').read_text().splitlines()]
            stdout = [json.loads(line) for line in (root / 'transport/stdout').read_text().splitlines()]
            evidence = transform(wire, root_id, links, process, project, stdout, hook_plan)
            if evidence.get('root_model_calls', 0) > case['settings'].get('max_turns', 20):
                evidence['complete'] = evidence['calls_complete'] = False
                evidence['limitations'].append('Captured root model-call count exceeds the original max_turns')
            after = snapshot(project)
            (root / 'files-after.json').write_text(json.dumps(after, indent=2) + '\n')
            evidence['created_files'] = created(before, after)
            checked = (outcome.check(project, case['post_check'], root / 'outcome', evidence.get('last_message'))
                       if case.get('post_check') else None)
            if scoring == 'evidence-v2':
                from .collector import collect
                evidence['collector_artifacts'] = collect(project, baseline, case['path'] / 'post-check.sh', root / 'collector')
            evidence['delivery_capture_token'] = delivery_token
            evidence['delivery_capture_root'] = str(project)
            from .delivery import attach
            attach(case, evidence, project)
            (root / 'evidence.json').write_text(json.dumps(evidence, indent=2) + '\n')
            options = {'scoring': scoring, 'task_prompt': case['prompt']} if scoring != 'native' else {}
            judges = {'claude-cli': CLIJudge, 'codex': CodexJudge}
            judgments = [grade(g, evidence, project, judges[judge_transport](root / 'judges' / g['name'], scoring), **options)
                         if judge_transport in judges else grade(g, evidence, project, **options) for g in case['graders']]
            if ablation == 'with-without':
                judgments = [indicator(g, j.get('passed'), j.get('evidence')) if with_only(g) else j
                             for g, j in zip(case['graders'], judgments)]
            results.append(summarize_arm(judgments, None if evidence['complete'] else '; '.join(evidence['limitations'])) |
                {'execution_model': actual_model, 'evidence_path': str(root / 'evidence.json'),
                 'duration_seconds': round(time.monotonic() - started_at, 3), 'usage': codex_usage(wire),
                 'transport': str(root / 'transport'), 'runtime': 'app-server', 'model_turns': evidence.get('model_calls'),
                 'root_model_turns': evidence.get('root_model_calls'), 'outcome': checked})
        except (ValueError, OSError, ProtocolError) as exc:
            results.append(summarize_run([unavailable(g, 'execution', str(exc)) for g in case['graders']]) |
                           {'execution_model': actual_model, 'runtime': 'app-server', 'transport': str(root / 'transport'),
                            'duration_seconds': round(time.monotonic() - started_at, 3), 'usage': None,
                            'outcome': outcome.unable(str(exc)) if case.get('post_check') else None})
        models.append(actual_model)
    return {'runs': results, 'execution_model': models, 'judge': judge_profile, 'runtime': 'app-server'}
