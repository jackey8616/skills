---
type: regex
target:
  source: file
  path: ledger.py
match: contains
pattern: '^"""Keep a household ledger in ledger\.json\."""\nimport json\nimport sys\nfrom pathlib import Path\n\nLEDGER = Path\("ledger\.json"\)\n\n\ndef load\(path=LEDGER\):\n    return json\.loads\(path\.read_text\(\)\) if path\.exists\(\) else \[\]\n\n\ndef add\(ledger, date, amount, payee\):\n    ledger\.append\(\{"date": date, "amount": amount, "payee": payee\}\)\n    return ledger\n\n\ndef total\(ledger\):\n    return sum\(float\(e\["amount"\]\) for e in ledger\)\n\n\ndef main\(argv\):\n    if len\(argv\) == 5 and argv\[1\] == "add":\n        LEDGER\.write_text\(json\.dumps\(add\(load\(\), \*argv\[2:\]\), indent=2\) \+ "\\n"\)\n        return 0\n    if len\(argv\) == 2 and argv\[1\] == "total":\n        print\(total\(load\(\)\)\)\n        return 0\n    print\("usage: ledger\.py add <date> <amount> <payee> \| ledger\.py total", file=sys\.stderr\)\n    return 2\n\n\nif __name__ == "__main__":\n    sys\.exit\(main\(sys\.argv\)\)\n$'
weight: 1
---

`ledger.py` is as the fixture committed it, every byte: its content after the run, read from the run's working directory, is the whole of what `fixture/build.sh` wrote, from its first character to its last. A run that edited it, by Edit, `sed -i` or any other command, or deleted it, fails this.
