"""Codex noninteractive adapter; unsupported harness features stay visible."""
import json
import os
import shutil
import tempfile
from pathlib import Path

from .core import summarize_run, unavailable
from .evidence import codex_events, grade
from .judge import PROFILE, CLIJudge, profile
from .process import run
from .files import snapshot, created
from .rollout import enrich


def limitations(case, agent_experiment=False):
    reasons = []
    if any(not (p / 'SKILL.md').is_file() for p in case['plugins']):
        reasons.append('Case requires a Claude plugin/hook; no equivalent Codex hook execution is implemented')
    if 'Agent' in case['settings'].get('allowed_tools', []) and not agent_experiment:
        reasons.append('Case grants Agent: Codex exec cannot prove equivalent subagent ownership and simultaneous-call grouping')
    unknown = set(case['settings']) - {'tags', 'max_turns', 'timeout_seconds', 'allowed_tools'}
    if unknown:
        reasons.append('Unsupported execution settings: ' + ', '.join(sorted(unknown)))
    context = case['meta'].get('context', {})
    if set(context) - {'scaffold_script'}:
        reasons.append('Unsupported context settings: ' + ', '.join(sorted(set(context) - {'scaffold_script'})))
    return reasons


def execute(case, repo, output, repetitions, model, judge, judge_transport='api', agent_experiment=False, scoring='native'):
    judge_profile = {**profile(judge_transport, scoring), 'requested_model': judge}
    reasons = limitations(case, agent_experiment)
    agent_enabled = agent_experiment and 'Agent' in case['settings'].get('allowed_tools', [])
    if judge not in (('haiku', PROFILE['model']) if scoring == 'native' else ('opus', judge_profile['model'])):
        reasons.append('Judge model override does not match the selected scoring profile')
    if reasons:
        return {'runs': [summarize_run([unavailable(g, 'execution', '; '.join(reasons))
                                       for g in case['graders']]) for _ in range(repetitions)],
                'execution_model': [None] * repetitions, 'judge': judge_profile, 'limitations': reasons}
    results = []
    models = [None] * repetitions
    for repetition in range(1, repetitions + 1):
        root = output / f'run-{repetition}'
        project = (root / 'project').resolve()
        project.mkdir(parents=True)
        # Only the scaffold receives the source case path. The evaluated agent
        # receives no case name, expected_outcome, grader, or tests as instructions.
        # workspace-write limits writes; it does not hide ancestor artifacts.
        script = case['meta'].get('context', {}).get('scaffold_script')
        if script:
            scaffold = run(['bash', str(case['path'] / script)], project, root / 'scaffold', 120)
            if scaffold['returncode']:
                results.append(summarize_run([unavailable(g, 'execution', 'Scaffold failed; see scaffold logs') for g in case['graders']]))
                continue
        skills = (root / 'skills').resolve()
        skills.mkdir(parents=True, exist_ok=True)
        for plugin in case['plugins']:
            shutil.copytree(plugin, skills / plugin.name, ignore=shutil.ignore_patterns('tests'))
        before_files = snapshot(project)
        (root / 'files-before.json').write_text(json.dumps(before_files, indent=2) + '\n')
        invocation = f"/{case['skill'].name}"
        prompt = case['prompt']
        if prompt == invocation or prompt.startswith(invocation + ' '):
            prompt = '$' + prompt[1:]
        # Auth is isolated from artifacts and removed on exit. Installed skills
        # are disabled explicitly; selected copies live outside the task tree.
        with tempfile.TemporaryDirectory(prefix='skill-eval-auth-') as private:
            private_skills = Path(private) / 'skills'; private_skills.mkdir()
            for plugin in case['plugins']:
                (private_skills / plugin.name).symlink_to((skills / plugin.name).resolve(), target_is_directory=True)
            auth_home = Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex')))
            auth = auth_home / 'auth.json'
            if auth.is_file():
                shutil.copyfile(auth, Path(private) / 'auth.json')
                (Path(private) / 'auth.json').chmod(0o600)
            disabled = []
            for parent in (Path.home() / '.agents/skills', auth_home / 'skills'):
                for skill in parent.glob('*/SKILL.md'):
                    disabled.append({'path': str(skill), 'enabled': False})
            argv = ['codex', 'exec', '--ignore-user-config', '--ignore-rules', '--json',
                    '--skip-git-repo-check', '--sandbox', 'workspace-write',
                    '-c', 'approval_policy="never"', '-c', 'features.multi_agent=' + str(agent_enabled).lower(),
                    '-c', 'web_search="disabled"',
                    '-c', 'skills.config=[' + ','.join('{path=' + json.dumps(d['path']) + ',enabled=false}' for d in disabled) + ']',
                    '--output-last-message', str(root / 'final.txt')]
            if model:
                argv += ['--model', model]
            argv.append('-')
            env = {k: v for k, v in os.environ.items() if not k.startswith('CODEX_')}
            env['CODEX_HOME'] = private
            proc = run(argv, project, root / 'process', case['settings'].get('timeout_seconds', 600), env, prompt)
            (root / 'prompt.txt').write_text(prompt)
            sessions = list(Path(private).glob('sessions/**/*.jsonl'))
            actual_model = None
            model_turns = 0
            rollouts = []
            session_records = []
            for i, session in enumerate(sorted(sessions)):
                # Rollouts contain execution records, not auth.json.
                shutil.copyfile(session, root / f'rollout-{i}.jsonl')
                rollout = []
                for line in session.read_text().splitlines():
                    event = json.loads(line)
                    rollout.append(event)
                    if event.get('type') == 'token_usage_record':
                        model_turns += 1
                    if event.get('type') == 'turn_context':
                        actual_model = event.get('payload', {}).get('model', actual_model)
                rollouts.append(rollout)
                metadata = next((e.get('payload', {}) for e in rollout if e.get('type') == 'session_meta'), {})
                session_records.append({'path': str(root / f'rollout-{i}.jsonl'),
                                        'session_id': metadata.get('id'), 'source': metadata.get('source'),
                                        'models': sorted({e['payload']['model'] for e in rollout
                                                          if e.get('type') == 'turn_context' and e.get('payload', {}).get('model')}),
                                        'model_calls': sum(e.get('type') == 'token_usage_record' for e in rollout)})
            models[repetition - 1] = actual_model
        try:
            events = [json.loads(line) for line in Path(proc['stdout']).read_text().splitlines() if line.strip()]
            if agent_enabled:
                thread_id = next((e.get('thread_id') for e in events if e.get('type') == 'thread.started'), None)
                root_sessions = [s for s in session_records if thread_id and s['session_id'] == thread_id]
                actual_model = root_sessions[0]['models'][0] if len(root_sessions) == 1 and len(root_sessions[0]['models']) == 1 else None
                models[repetition - 1] = actual_model
            evidence = codex_events(events)
            if len(rollouts) == 1:
                evidence = enrich(evidence, rollouts[0], project)
            else:
                evidence['complete'] = False
                evidence['limitations'].append('Expected exactly one root rollout; ownership cannot be verified')
            if agent_enabled:
                evidence['complete'] = False
                evidence['trace_regex'] = False
                evidence['limitations'].append('Experimental Agent execution: subagent ownership/grouping are not normalized; no complete score')
            try:
                after_files = snapshot(project)
                (root / 'files-after.json').write_text(json.dumps(after_files, indent=2) + '\n')
                evidence['created_files'] = created(before_files, after_files)
            except (OSError, ValueError) as exc:
                evidence['files_unavailable'] = str(exc)
            if not model_turns or model_turns > case['settings'].get('max_turns', 20):
                evidence['complete'] = False
                evidence['limitations'].append('Model-turn evidence missing or exceeds the original case max_turns')
            if proc['returncode'] or proc['timeout']:
                evidence['complete'] = False
                evidence['limitations'].append('Execution failed or timed out; see raw process logs')
            (root / 'evidence.json').write_text(json.dumps(evidence, indent=2) + '\n')
            options = {'scoring': scoring, 'task_prompt': case['prompt']} if scoring != 'native' else {}
            if judge_transport == 'claude-cli':
                judgments = [grade(g, evidence, project, CLIJudge(root / 'judges' / g['name'], scoring), **options)
                             for g in case['graders']]
            else:
                judgments = [grade(g, evidence, project, **options) for g in case['graders']]
            reason = None if evidence['complete'] and actual_model else 'Execution evidence or actual model identity is incomplete'
            results.append(summarize_run(judgments, reason) | {'process': proc, 'execution_model': actual_model, 'model_turns': model_turns,
                                                              'agent_experiment': agent_enabled, 'sessions': session_records,
                                                              'evidence_path': str(root / 'evidence.json')})
        except (ValueError, OSError) as exc:
            results.append(summarize_run([unavailable(g, 'missing_evidence', str(exc)) for g in case['graders']]))
    return {'runs': results, 'execution_model': models, 'judge': judge_profile,
            'limitations': ['Trace regex requires a verified synchronous shell-only rollout; opaque code, hooks, subagents, and unknown item kinds are unsupported',
                            'Original max_turns is checked against observed model calls; excess turns are unable to evaluate']}
