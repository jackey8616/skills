"""The follow rate's evaluator: each case with its skill loaded, graded by its graders.

A suite's case, a set of skills measured together over several turns, is
the complete rate's alone: the follow rate selects none, and its catalog
lists each as not run, with why."""
from . import claude, codex_app
from .core import aggregate, summarize_run, unavailable
from .judge import PROFILE, profile
from .pins import SELF_JUDGE_TRANSPORT
from .runner import Rate


SUITE_REASON = ('A suite case runs in the complete rate only: claude plugin eval sends one prompt, '
                'and each skill\'s own cases measure whether it follows its rules')


class FollowRate(Rate):
    name = 'follow-rate'
    runs = 3
    model_help = 'the model under test; never changes the judge'

    def __init__(self, description=''):
        self.description = description

    def select(self, cases):
        """Every skill's case; no suite's."""
        return [c for c in cases if not c['suite']]

    def catalog_select(self, cases):
        """Every case, a suite's listed as not run, with why."""
        return cases

    def catalog_reasons(self, case, vendor):
        if case['suite']:
            return [SUITE_REASON]
        if vendor != 'codex':
            return []
        try:
            codex_app.selected_skills(case)
            return codex_app.unsupported_graders(case)
        except (OSError, ValueError) as exc:
            return [str(exc)]

    def header(self, vendor):
        # Each vendor judges its own runs' llm graders.
        judge = profile('codex') if vendor == 'codex' else PROFILE
        return {'judge': {'transport': SELF_JUDGE_TRANSPORT[vendor], 'model': judge['model']}}

    def run(self, case, repo, dest, number, model, vendor):
        if vendor == 'codex':
            return codex_app.one_run(case, repo, dest, number, model)
        return claude.one_run(case, repo, dest, number, model)

    def fields(self, case, runs, vendor):
        if vendor == 'codex':
            return codex_app.fields(runs)
        return claude.fields(runs)

    def unable(self, case, category, reason):
        # A case with no grader, a suite's, keeps the reason itself.
        return summarize_run([unavailable(g, category, reason) for g in case['graders']],
                             None if case['graders'] else reason)

    def summarize(self, cases):
        return aggregate(cases)

    def exit_status(self, report):
        if report['summary']['unable']:
            return 2
        return int(report['summary']['failed'] > 0)
