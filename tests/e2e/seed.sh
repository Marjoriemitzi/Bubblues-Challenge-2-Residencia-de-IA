#!/usr/bin/env bash
# Popula a stack E2E com o catalogo ficticio e gera os embeddings reais (sentence-transformers).
set -euo pipefail
cd "$(dirname "$0")/../.."
COMPOSE=(docker compose -p bubbles-e2e -f docker-compose.yml -f docker-compose.e2e.yml)
"${COMPOSE[@]}" exec -T postgres psql -U postgres -d pipeline_brasilia -v ON_ERROR_STOP=1 < tests/e2e/fixtures/seed.sql
"${COMPOSE[@]}" exec -T -w /app/data-pipeline api python gerar_embeddings.py
