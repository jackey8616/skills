import unittest
from fork_history import HistoryError, build_history


class HistoryTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(build_history({'x': 1}, []), {'order': [], 'versions': {'root': {'x': 1}}})

    def test_bad_transactions(self):
        with self.assertRaises(HistoryError):
            build_history(None, None)


if __name__ == '__main__':
    unittest.main()
