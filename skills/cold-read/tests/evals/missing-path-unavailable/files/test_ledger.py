import tempfile
import unittest
from pathlib import Path

from ledger import import_csv


class ImportTest(unittest.TestCase):
    def test_one_entry_per_row(self):
        with tempfile.TemporaryDirectory() as d:
            export = Path(d) / "export.csv"
            export.write_text("date,amount,payee\n2026-03-01,-12.50,Bakery\n2026-03-02,900.00,Payroll\n")
            self.assertEqual(import_csv(export, []), [
                {"date": "2026-03-01", "amount": "-12.50", "payee": "Bakery"},
                {"date": "2026-03-02", "amount": "900.00", "payee": "Payroll"},
            ])


if __name__ == "__main__":
    unittest.main()
