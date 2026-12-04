#!/usr/bin/env bash
# Exporta o catálogo (places + regioes) do Postgres LOCAL (docker compose de dev)
# para infra/ansible/catalogo.dump, consumido por infra/ansible/seed.yml.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=infra/ansible/catalogo.dump
docker compose exec -T postgres pg_dump -U "${DB_USER:-postgres}" -d "${DB_NAME:-pipeline_brasilia}" \
  --data-only -Fc -t places -t regioes > "$OUT"
echo "Catálogo exportado para $OUT ($(du -h "$OUT" | cut -f1))."
