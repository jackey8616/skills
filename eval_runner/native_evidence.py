"""Collect evidence around native plugin eval without changing agent permissions."""
import json
import os
import shlex
import shutil
import sys
from pathlib import Path

import yaml

from . import collector
from .core import summarize_run, unavailable
from .evidence import grade
from .judge import CLIJudge, profile


def instrument(case, repo, snapshot, output):
    """Wrap only the disposable scaffold, recording its exact original bytes."""
    directory = snapshot / case['path'].relative_to(repo)
    metadata = directory / 'case.yaml'
    original_metadata = metadata.read_bytes()
    meta = yaml.safe_load(original_metadata)
    script = meta.get('context', {}).get('scaffold_script')
    command = ''
    record = {'case_sha256': collector.digest(original_metadata), 'original_scaffold': script,
              'purpose': 'Read-only baseline capture after original scaffold, before native agent',
              'agent_prompt_and_graders': 'unchanged', 'permissions': 'native plugin eval sandbox unchanged'}
    if script:
        source = directory / script
        saved = source.with_name('.collector-original-' + source.name)
        if saved.exists():
            raise ValueError('Collector scaffold name collision')
        source.rename(saved)
        record['scaffold_sha256'] = collector.digest(saved.read_bytes())
        command = 'bash ' + shlex.quote(str(saved)) + '\n'
    else:
        source = directory / '.collector-scaffold.sh'
        if source.exists():
            raise ValueError('Collector scaffold name collision')
        meta.setdefault('context', {})['scaffold_script'] = source.name
        metadata.write_text(yaml.safe_dump(meta, sort_keys=False))
    source.write_text('#!/usr/bin/env bash\nset -e\n' + command
        + shlex.join([sys.executable, str(Path(collector.__file__).resolve())])
        + ' "$PWD" ' + shlex.quote(str(output / 'baselines')) + '\n')
    record['wrapper'] = source.read_text()
    record['instrumented_case_sha256'] = collector.digest(metadata.read_bytes())
    (output / 'instrumentation.json').write_text(json.dumps(record, indent=2) + '\n')


def project_source(events, output):
    init = next(e for e in events if e.get('type') == 'system' and e.get('subtype') == 'init')
    original = Path(init['cwd']).resolve()
    baseline = output / 'baselines' / (collector.digest(str(original).encode()) + '.json')
    before = json.loads(baseline.read_text())
    if before['project'] != str(original) or original.name != 'cwd' or original.parent.name != 'home':
        raise ValueError('Native project does not match captured scaffold baseline')
    kept = original.parent.parent
    sealed = kept / 'sealed'
    # Claude 2.1.314 moves kept home/tmp into sealed (mode 000) at completion.
    # Read/copy it only; never run git or project commands in the kept directory.
    if sealed.is_symlink() or kept.is_symlink():
        raise ValueError('Native kept directory is linked')
    if sealed.exists():
        os.chmod(kept, 0o700)
        os.chmod(sealed, 0o700)
        source = sealed / 'home' / 'cwd'
    else:
        source = original
    if source.resolve() != source or not source.is_dir():
        raise ValueError('Native final project is unavailable')
    return source, before


def project_copy(events, output, number):
    source, before = project_source(events, output)
    dest = output / f'captured-project-{number}'
    shutil.copytree(source, dest, symlinks=True)
    return dest, before


def score(case, output, runs, transport):
    results = []
    for number, original in enumerate(runs, 1):
        try:
            events = [json.loads(line) for line in Path(original['trace_copy']).read_text().splitlines() if line.strip()]
            ends = [e for e in events if e.get('type') == 'result' and not e.get('parent_tool_use_id')]
            if (original.get('execution_model') is None or original['native'].get('error')
                    or not ends or ends[-1].get('subtype') != 'success' or ends[-1].get('is_error') is not False
                    or ends[-1].get('stop_reason') != 'end_turn'):
                raise ValueError('Native execution is incomplete')
            project, before = project_copy(events, output, number)
            artifacts = collector.collect(project, before, case['path'] / 'post-check.sh',
                                          output / f'collector-{number}', relocated=True)
            evidence = {'trace': events, 'complete': True, 'ownership': True, 'trace_regex': True,
                        'last_message': ends[-1].get('result'), 'collector_artifacts': artifacts}
            from .delivery import attach
            init = next(e for e in events if e.get('type') == 'system' and e.get('subtype') == 'init')
            if original.get('delivery_evidence_path'):
                evidence['delivery'] = json.loads(Path(original['delivery_evidence_path']).read_text())['delivery']
            else:
                source, _ = project_source(events, output)
                attach(case, evidence, source, origin=Path(init['cwd']))
            (output / f'evidence-{number}.json').write_text(json.dumps(evidence, indent=2) + '\n')
            judgments = []
            for g, old in zip(case['graders'], original['judgments']):
                if g['config']['type'] != 'llm':
                    judgments.append(old)
                    continue
                options = {'scoring': 'evidence-v2', 'task_prompt': case['prompt']}
                if transport == 'claude-cli':
                    options['llm_transport'] = CLIJudge(output / f'judges-{number}' / g['name'], 'evidence-v2')
                judgments.append(grade(g, evidence, project, **options))
        except (OSError, ValueError, KeyError, StopIteration) as exc:
            judgments = [unavailable(g, 'missing_evidence', str(exc)) for g in case['graders']]
        results.append({**summarize_run(judgments), 'execution_model': original.get('execution_model'),
                        'native_normalized': original, 'trace_copy': original.get('trace_copy'),
                        **({'delivery_evidence_path': original['delivery_evidence_path']} if original.get('delivery_evidence_path') else {}),
                        'judge': profile(transport, 'evidence-v2')})
    return results
