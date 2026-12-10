# Guia de Deploy — Bubbles Backend, LangGraph, PostgreSQL e Apache Airflow

## 1. Configuração de Ambiente

Na raiz do repositório, crie o `.env` a partir do modelo:

    cp .env.example .env

Preencha no `.env` (sem duplicar variáveis):
- `DB_PASSWORD`.
- `APP_ENV`: `development` localmente (como no `.env.example`). Sem `APP_ENV` a API assume `production`.
- `JWT_SECRET_KEY` em produção: no mínimo 32 caracteres, gerado com `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Fora de `development`/`test` a API não sobe com o valor de exemplo.
- `DEEPSEEK_API_KEY` (opcional: sem chave, NLU, Retrieval e Communication operam em fallback determinístico).
- `OPENAI_API_KEY` / `TTS_API_KEY` (opcional: para síntese de voz via OpenAI TTS).

## 2. Subir Stack Completa (PostgreSQL + FastAPI + Apache Airflow)

    docker-compose up -d --build

- **API FastAPI:** `http://localhost:8000` (Swagger em `http://localhost:8000/docs`)
- **Apache Airflow UI:** `http://localhost:8080` (credenciais definidas no `.env`, padrão `admin` / `admin`)

## 3. Carga de Dados OSM e Embeddings (pgvector)

Dispare a DAG `bubbles_pipeline_dados_osm` pela UI do Airflow ou via CLI:

    docker-compose exec airflow-scheduler airflow dags trigger bubbles_pipeline_dados_osm

Para aplicar os schemas manualmente via Python:

    python -m backend.app.migrations

## 4. Verificação de Saúde e Testes

    curl -fsS http://localhost:8000/health
    curl -s http://localhost:8000/ready | python3 -m json.tool
    pytest backend/tests/ -v

## 5. DAGs do Apache Airflow

1. **`bubbles_agendamento_encontros` (`*/5 * * * *`)**:
   - `dispatch_meeting_reminders`: envia lembretes 24h, 2h e 60m antes do encontro e pushes Expo.
   - `evaluate_checkin_quorum`: fecha o Check-in Final e exige quórum mínimo de **3 confirmados** (`cancelado_quorum` abaixo do piso; `confirmado` com Pauta Quebra-Gelo quando atingido).
   - `audit_post_meeting_presence`: apura presença pós-encontro e aplica penalidade de No-Show (preservando isenção de desistência prévia).
2. **`bubbles_pipeline_dados_osm` (`0 4 * * 0` + disparo manual)**:
   - `extract_osm_and_regions` → `transform_and_load_places` → `curate_and_generate_embeddings` → `verify_catalog_integrity`.
