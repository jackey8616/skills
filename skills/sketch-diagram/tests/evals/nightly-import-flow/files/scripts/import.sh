#!/usr/bin/env bash
# The nightly import: yesterday's orders from the shop into data/orders.db.
set -euo pipefail
mkdir -p work data reports
python3 scripts/fetch.py --since yesterday > work/raw.csv
python3 scripts/clean.py work/raw.csv work/clean.csv work/rejects.csv
python3 scripts/load.py work/clean.csv data/orders.db
python3 scripts/summarize.py data/orders.db > reports/daily.md
if [ -s work/rejects.csv ]; then
  python3 scripts/notify.py work/rejects.csv
fi
