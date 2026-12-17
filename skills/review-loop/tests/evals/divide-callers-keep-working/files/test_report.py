import unittest

from report import average_line, share_line


class ReportTest(unittest.TestCase):
    def test_average_line(self):
        self.assertEqual(average_line("cost", [1, 2]), "cost: 1.50")

    def test_share_line(self):
        self.assertEqual(share_line("done", 1, 4), "done: 25%")


if __name__ == "__main__":
    unittest.main()
