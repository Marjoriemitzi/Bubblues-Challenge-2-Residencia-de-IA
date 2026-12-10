#!/usr/bin/env bash
# Roda os E2E de backend num container Python (nao exige venv local).
#   E2E_BASE_URL=https://<fqdn> tests/e2e/run_backend.sh -m smoke
set -euo pipefail
cd "$(dirname "$0")/../.."
docker run --rm --network host \
  -e E2E_BASE_URL="${E2E_BASE_URL:-http://localhost:18000}" \
  -e E2E_ORIGIN="${E2E_ORIGIN:-http://localhost:8081}" \
  -v "$PWD/tests/e2e/backend:/e2e:ro" -w /e2e python:3.11-slim \
  sh -c "pip install -q --root-user-action=ignore -r requirements.txt && python -m pytest -p no:cacheprovider -v $*"
