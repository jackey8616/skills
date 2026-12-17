"""The follow rate's evaluator: each case with its skill loaded, graded by its graders."""
from . import agy_run, claude, codex_app
from .core import aggregate, summarize_run, unavailable
from .judge import PROFILE, profile
from .pins import SELF_JUDGE_TRANSPORT
from .runner import Rate


class FollowRate(Rate):
    name = 'follow-rate'
    runs = 3
    model_help = 'the model under test; never changes the judge'

    def __init__(self, description=''):
        self.description = description

    def catalog_reasons(self, case, vendor):
        if vendor == 'claude':
            return []
        try:
            codex_app.selected_skills(case)
            return codex_app.unsupported_graders(case, *(['agy'] if vendor == 'agy' else []))
        except (OSError, ValueError) as exc:
            return [str(exc)]

    def header(self, vendor):
        # Each vendor judges its own runs' llm graders.
        judge = PROFILE if vendor == 'claude' else profile(vendor)
        return {'judge': {'transport': SELF_JUDGE_TRANSPORT[vendor], 'model': judge['model']}}

    def run(self, case, repo, dest, number, model, vendor):
        if vendor == 'agy':
            return agy_run.one_run(case, repo, dest, number, model)
        if vendor == 'codex':
            return codex_app.one_run(case, repo, dest, number, model)
        return claude.one_run(case, repo, dest, number, model)

    def fields(self, case, runs, vendor):
        if vendor == 'agy':
            return agy_run.fields(runs)
        if vendor == 'codex':
            return codex_app.fields(runs)
        return claude.fields(runs)

    def unable(self, case, category, reason):
        return summarize_run([unavailable(g, category, reason) for g in case['graders']])

    def summarize(self, cases):
        return aggregate(cases)

    def exit_status(self, report):
        if report['summary']['unable']:
            return 2
        return int(report['summary']['failed'] > 0)
