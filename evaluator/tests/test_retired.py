"""A skill's tests/evals/complete-rate-retired.txt: what eval_runner.retired
reads from it, and that the complete rate leaves each case it lists out while
the follow rate keeps it. Offline: no run, no model."""
import tempfile
import unittest
from pathlib import Path

from eval_runner import retired
from eval_runner.complete import CompleteRate
from eval_runner.core import discover
from eval_runner.follow import FollowRate

REPO = Path(__file__).resolve().parents[2]


class ReadTests(unittest.TestCase):
    def read(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            if text is not None:
                (Path(tmp) / retired.FILE).write_text(text)
            return retired.read(tmp)

    def test_no_file_retires_nothing(self):
        self.assertEqual(self.read(None), ({}, []))

    def test_each_line_is_a_case_and_why(self):
        found, problems = self.read('# a comment\n\nold-case: 10/10 without the skill\n'
                                    '  other-case :  why: with a colon  \n')
        self.assertEqual(found, {'old-case': '10/10 without the skill', 'other-case': 'why: with a colon'})
        self.assertEqual(problems, [])

    def test_a_line_that_is_not_a_case_and_why_is_a_problem(self):
        for line in ('no colon here', 'no-why:', ': no case', 'two words: why'):
            with self.subTest(line=line):
                found, problems = self.read(f'good: why\n{line}\n')
                self.assertEqual(found, {'good': 'why'})
                self.assertEqual(problems, ['line 2 is not `<case>: <why>`'])

    def test_a_case_listed_twice_is_a_problem(self):
        found, problems = self.read('a: one\na: two\n')
        self.assertEqual(found, {'a': 'one'})
        self.assertEqual(problems, ['a is listed twice'])


class RepoTests(unittest.TestCase):
    def test_every_skills_list_reads_clean(self):
        for evals in (REPO / 'skills').glob('*/tests/evals'):
            with self.subTest(skill=evals.parts[-3]):
                found, problems = retired.read(evals)
                self.assertEqual(problems, [])
                for case in found:
                    # Kept as measured: both files the complete rate ran.
                    self.assertTrue((evals / case / 'post-check.sh').is_file(), case)
                    self.assertTrue((evals / case / 'baseline-prompt.md').is_file(), case)

    def test_the_complete_rate_leaves_a_retired_case_out_and_the_follow_rate_keeps_it(self):
        for skill in ('review-loop', 'test-first-code-review'):
            with self.subTest(skill=skill):
                gone = retired.read(REPO / 'skills' / skill / 'tests/evals')[0]
                self.assertTrue(gone)
                cases = discover(REPO, f'skills/{skill}')
                every = {c['path'].name for c in cases}
                chosen = {c['path'].name for c in CompleteRate().select(cases)}
                followed = {c['path'].name for c in FollowRate().select(cases)}
                self.assertLessEqual(set(gone), every)
                self.assertEqual(chosen & set(gone), set())
                self.assertLessEqual(set(gone), followed)
                # Each skill still has cases the complete rate runs.
                self.assertTrue(chosen)
                for c in cases:
                    self.assertEqual(c['retired'], gone.get(c['path'].name))


if __name__ == '__main__':
    unittest.main()
