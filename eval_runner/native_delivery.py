"""Apply the delivery policy after native Claude execution, in either arm.

Native scores remain in native_normalized. Only the delivery judgment is
replaced; other graders retain the native runner's votes and evidence.
"""
import json
from pathlib import Path

from . import delivery
from .core import summarize_arm, unavailable
from .evidence import grade
from .judge import CLIJudge
from .native_evidence import project_source


def score_delivery(case, output, runs, transport, arm):
    results = []
    for number, original in enumerate(runs, 1):
        evidence = {'complete': False, 'trace': [], 'last_message': None}
        project = output / 'unavailable-project'
        token_path = output / 'delivery-token.json'
        if token_path.is_file():
            evidence['delivery_capture_token'] = json.loads(token_path.read_text())
        try:
            events = [json.loads(line) for line in Path(original['trace_copy']).read_text().splitlines() if line.strip()]
            ends = [e for e in events if e.get('type') == 'result' and not e.get('parent_tool_use_id')]
            evidence['trace'] = events
            evidence['complete'] = bool(original.get('execution_model') and not original['native'].get('error')
                and ends and ends[-1].get('subtype') == 'success' and ends[-1].get('is_error') is False
                and ends[-1].get('stop_reason') == 'end_turn')
            evidence['last_message'] = ends[-1].get('result') if ends else None
            project, _ = project_source(events, output)
            init = next(e for e in events if e.get('type') == 'system' and e.get('subtype') == 'init')
            evidence['delivery_capture_root'] = str(Path(init['cwd']).resolve())
            delivery.attach(case, evidence, project, origin=Path(init['cwd']))
        except (OSError, ValueError, KeyError, StopIteration) as exc:
            evidence['delivery'] = {'policy': delivery.POLICY, 'state': 'unable',
                'reason': 'collection: ' + str(exc), 'diagnostics': [], 'sources': [], 'documents': {}}
        dest = output / f'delivery-{arm}-{number}.json'
        dest.write_text(json.dumps(evidence, indent=2) + '\n')
        by_name = {g['name']: g for g in original['judgments']}
        judgments = []
        for g in case['graders']:
            if not delivery.applies(g):
                judgments.append(by_name.get(g['name']) or unavailable(g, 'missing_evidence', 'Native judgment unavailable'))
                continue
            # Native Claude evaluation already uses the signed-in CLI; this
            # replacement must not introduce an API-key prerequisite.
            options = {}
            if transport in ('api', 'claude-cli'):
                options['llm_transport'] = CLIJudge(output / f'delivery-judges-{arm}-{number}' / g['name'])
            judgments.append(grade(g, evidence, project, **options))
        judgments.extend(original.get('indicators', []))
        results.append({**original, **summarize_arm(judgments, original.get('reason')),
                        'native_normalized': original, 'delivery_evidence_path': str(dest)})
    return results
