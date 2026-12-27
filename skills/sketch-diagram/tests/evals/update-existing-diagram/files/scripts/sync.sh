#!/usr/bin/env bash
# Hourly: the catalog out of Postgres, checked, and up to the CDN bucket.
set -euo pipefail
python3 scripts/export.py > out/catalog.json
python3 scripts/validate.py out/catalog.json
python3 scripts/upload.py out/catalog.json s3://cdn-catalog/catalog.json
