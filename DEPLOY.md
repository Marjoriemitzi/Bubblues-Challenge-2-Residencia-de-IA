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

## 6. Testes E2E (antes de qualquer deploy)

Stack isolada (portas 55432/18000), sem Airflow e sem LLM, com catálogo fictício `[E2E]`:

    make e2e        # sobe Postgres+API, seed + embeddings, pytest (API real), Playwright (Expo Web e web Vite)
    make e2e-down

Os testes rodam em containers (`python:3.11-slim` e `mcr.microsoft.com/playwright`), então não é preciso ter Node ou venv local. Na CI, o workflow `.github/workflows/e2e.yml` faz o mesmo.

## 6.1 Entrada por voz (Whisper local)

- **Fluxo:** o botão **Falar** do app e do web grava o pedido (expo-audio ou MediaRecorder) e envia para `POST /api/intent/transcribe` (multipart, campo `audio`). O texto devolvido preenche o campo do pedido, que segue o fluxo normal de `/api/intent`.
- **Privacidade (RNF02):** o áudio serve só para interpretar o pedido. Ele é transcrito por `faster-whisper` dentro do container da API, nunca sai do servidor e o arquivo temporário é apagado logo depois.
- **Desempenho medido em 2 vCPU** (modelo `small` int8): cerca de 4,5 s para 10 s de fala, usando aproximadamente 0,8 GB de RAM. O modelo fica no volume `hf_cache` e é carregado na subida (`WARMUP_WHISPER_ON_START=true`).
- **Variáveis:** `WHISPER_ENABLED`, `WHISPER_MODEL` (`tiny`, `base`, `small` ou `medium`), `WHISPER_CPU_THREADS`, `WHISPER_BEAM_SIZE` e `TRANSCRIPTION_MAX_BYTES` (padrão 10 MB).
- **Limite de uso:** as transcrições são atendidas uma por vez. Um pedido na fila por mais de 45 s recebe 503 e o app sugere digitar.
- **E2E:** `mobile/e2e/voice.spec.ts` e `frontend/e2e/voice.spec.ts` usam um microfone falso do Chromium com `tests/e2e/fixtures/pedido-voz.wav`.

## 6.2 Tracing no Langfuse

O tracing é ativado pelas chaves `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` (no vault, para produção), com `LANGFUSE_BASE_URL=https://us.cloud.langfuse.com`. Sem chave, ou sob pytest, `orchestrator/observabilidade.py` não faz nada.

| Trace | Observações | O que mostra |
|---|---|---|
| `voz` (tags `voz`, `android`/`ios`/`web`) | `voz.transcrever_pedido` → `whisper.transcrever` (generation) | Texto captado, duração do áudio e da fala (VAD), confiança por segmento (`avg_logprob`, `no_speech_prob`), tempos de fila/carga/transcrição. Recusas e erros aparecem como `WARNING`/`ERROR` com a etapa (`formato`, `tamanho`, `vazio`, `fila`, `whisper (...)`, `sem_fala`). |
| `intencao` (tag `nlu`) | `api.intent` → `llm.chat` | Interpretação do pedido (atividade, região) e as chamadas ao DeepSeek. |
| `recomendacao` (tag `busca`) | `pedido` → nós do grafo → tools e gate | Busca híbrida, auditoria e caminho percorrido no LangGraph. |

**Privacidade:**
- O áudio nunca é enviado ao Langfuse.
- O texto transcrito só vai para o trace com `LANGFUSE_LOG_TRANSCRIPTS=true`. Em produção esse valor vem de `langfuse_log_transcripts` em `group_vars`.
- O conteúdo das mensagens ao LLM só vai com `LANGFUSE_LOG_CONTENT=1`, que fica desligado em produção.

**Leitura pela API:** o Langfuse Cloud removeu `/api/public/traces` em 16/11/2026. Use `GET /api/public/v2/observations` e agrupe por `traceId`.

## 7. Deploy na Azure (VM `bubbles-vm`, North Central US)

O que vai para a VM: `postgres`, `api`, `caddy` (HTTPS automático) e o **`airflow-scheduler`**, sem a interface web do Airflow. `db-migrate` e `airflow-init` rodam como dependências one-shot.

| DAG | Na VM | Onde roda |
|---|---|---|
| `bubbles_agendamento_encontros` (lembretes, quórum, no-show) | **ativa**, a cada 5 minutos | VM |
| `bubbles_pipeline_dados_osm` (extração OSM + embeddings) | **pausada** | Airflow local → `make seed` |

O Ansible garante esses estados a cada deploy. Para acompanhar o Airflow na VM:

    ssh -i ~/.ssh/bubbles-vm.pem yan@<fqdn>
    cd /opt/bubbles && docker compose -p bubbles logs -f airflow-scheduler
    docker compose -p bubbles exec airflow-scheduler airflow dags list-runs -d bubbles_agendamento_encontros

| Camada | Ferramenta | O que faz |
|---|---|---|
| Rede/DNS | Terraform (`infra/terraform`) | Rótulo DNS `bubbles-api.northcentralus.cloudapp.azure.com`; NSG com 80/443 abertas e 22 só para `admin_cidrs`. A VM em si não é gerenciada pelo Terraform (lida via `data`). |
| VM | Ansible (`infra/ansible`) | Swap, fail2ban, Docker, sync do código, `.env` gerado a partir do vault, build do web, `docker compose up` |
| HTTPS | Caddy (`deploy/Caddyfile`) | `/api`, `/docs`, `/health`, `/ready` → API; demais rotas → web Vite (SPA) |
| App | EAS Update | Bundle publicado no canal `production`, aberto no **Expo Go** |

Pré-requisitos locais: `az login`, Terraform ≥ 1.6, Ansible (`ansible-galaxy collection install -r infra/ansible/requirements.yml`), a chave SSH da VM em `~/.ssh/bubbles-vm.pem` (permissão 600) e uma conta Expo.

    # 1. Infra (uma vez)
    cp infra/terraform/terraform.tfvars.example infra/terraform/terraform.tfvars   # subscription_id, admin_cidrs, chave SSH
    make infra                       # bootstrap do estado remoto + terraform apply (gera infra/ansible/inventory.ini)

    # 2. Segredos
    cp infra/ansible/group_vars/all/vault.yml.example infra/ansible/group_vars/all/vault.yml
    ansible-vault encrypt infra/ansible/group_vars/all/vault.yml

    # 3. Deploy (rodar de novo a cada release)
    make deploy

    # 4. Catálogo (1ª vez e após rodar o pipeline OSM no Airflow local)
    make seed                        # pg_dump local de places/regioes → VM + embeddings

    # 5. Verificação
    make smoke                       # pytest -m smoke contra https://<fqdn>

    # 6. App mobile (Expo Go)
    cd mobile && npx eas-cli login && npx eas-cli init && npx eas-cli update:configure   # uma vez
    make publish-mobile

Para abrir no Expo Go, use o QR em `https://qr.expo.dev/eas-update?slug=exp&projectId=<ID>&runtimeVersion=exposdk:58.0.0&channel=production`.

Observações:
- **Push remoto** não funciona no Expo Go (SDK 53+); para isso é preciso uma development build. Lembretes locais continuam funcionando.
- **Memória:** API, Postgres e scheduler somam cerca de 5 GB dos 7,7 GB da B2as_v2, mais 2 GB de swap. Não ative a DAG OSM na VM, porque ela disputa CPU e RAM com a API.

### Disco da VM
O disco tem 30 GB. Ao fim de cada `make deploy`, o Ansible apaga as imagens substituídas e limita o cache de build a `docker_build_cache_max` (4 GB, definido em `group_vars`). Os volumes, que guardam o banco e os modelos, nunca são apagados.

Para limpar manualmente, por SSH:
```bash
sudo docker image prune -af && sudo docker builder prune -af
```
Depois disso, o próximo deploy recompila tudo e leva alguns minutos a mais.

### SSH a partir de rede compartilhada (ex.: faculdade)
O SSH da VM só aceita chave (senha desativada) e só o IP de `admin_cidrs` é permanente. Para fazer deploy de outra rede:
```bash
make ssh-open     # libera a porta 22 só para o seu IP público atual (regra temporária na NSG)
make deploy       # ou seed, ssh etc.
make ssh-close    # remove a liberação
```
A regra `ssh-temporario` fica fora do Terraform, que a ignora (`terraform plan` não mostra drift).

