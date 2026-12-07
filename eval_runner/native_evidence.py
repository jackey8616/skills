"""Record each native run's fixture before the agent starts, without changing
agent permissions: the delivery graders read it."""
import json
import shlex
import sys
from pathlib import Path

import yaml

from . import collector
from .outcome import kept_project


def instrument(case, repo, snapshot, output, *, directory=None, name='instrumentation.json'):
    """Wrap only the disposable scaffold, recording its exact original bytes."""
    directory = directory or snapshot / case['path'].relative_to(repo)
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
    (output / name).write_text(json.dumps(record, indent=2) + '\n')


def project_source(events, output):
    init = next(e for e in events if e.get('type') == 'system' and e.get('subtype') == 'init')
    original = Path(init['cwd']).resolve()
    baseline = output / 'baselines' / (collector.digest(str(original).encode()) + '.json')
    before = json.loads(baseline.read_text())
    if before['project'] != str(original):
        raise ValueError('Native project does not match captured scaffold baseline')
    # Read/copy it only; never run git or project commands in the kept directory.
    return kept_project(original), before
