#!/usr/bin/env bash
# Fails the deploy unless the site answers on its health check within a minute.
set -euo pipefail
for _ in $(seq 12); do
  curl -fsS "$1/healthz" >/dev/null && exit 0
  sleep 5
done
echo "no answer from $1/healthz" >&2
exit 1
