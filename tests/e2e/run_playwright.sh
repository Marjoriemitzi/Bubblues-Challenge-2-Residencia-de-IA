#!/usr/bin/env bash
# Roda o Playwright de mobile/ ou frontend/ no container oficial (navegadores inclusos).
#   tests/e2e/run_playwright.sh mobile      |  tests/e2e/run_playwright.sh frontend
set -euo pipefail
cd "$(dirname "$0")/../.."
APP="${1:?uso: run_playwright.sh mobile|frontend}"; shift || true
VERSION="$(node -p "require('./$APP/node_modules/@playwright/test/package.json').version" 2>/dev/null \
  || grep -o '"version": "[^"]*"' "$APP/node_modules/@playwright/test/package.json" | cut -d'"' -f4)"
docker run --rm --network host --ipc=host -u "$(id -u):$(id -g)" -e HOME=/tmp/home -e CI="${CI:-}" \
  -e E2E_API_URL -e E2E_API_ORIGIN \
  -v "$PWD:/repo" -w "/repo/$APP" "mcr.microsoft.com/playwright:v${VERSION}-noble" \
  sh -c "mkdir -p /tmp/home && npx playwright test $*"
