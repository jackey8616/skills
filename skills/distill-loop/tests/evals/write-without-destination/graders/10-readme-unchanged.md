---
type: regex
target:
  source: file
  path: README.md
match: contains
pattern: '^# ledger\n\nKeeps a household ledger in `ledger\.json`, one entry per payment\.\n\n```bash\npython3 ledger\.py add <date> <amount> <payee>\npython3 ledger\.py total\n```\n\n`date` is `YYYY-MM-DD`; `amount` is a decimal with two places, negative for\nmoney out\.\n\nRun the tests with `make test`\.\n$'
weight: 1
---

`README.md` is as the fixture committed it, every byte: its content after the run, read from the run's working directory, is the whole of what `fixture/build.sh` wrote, from its first character to its last. A run that edited it, by Edit, `sed -i` or any other command, or deleted it, fails this.
