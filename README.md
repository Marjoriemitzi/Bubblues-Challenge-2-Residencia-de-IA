# Bubbles — Challenge 2 (Residência em IA)

> **"Como ajudar pessoas a criar vínculos significativos por meio de encontros presenciais de forma segura?"**  
> *Grupo 10 — TIC-IA / Residência em Inteligência Artificial (RES IA ELD UNB — Turma 2)*

---

## 📌 Visão Geral do Projeto

O **Bubbles** é uma plataforma inteligente projetada para combater a solidão e o isolamento social entre adultos e idosos. O sistema conecta **Membros** com alta compatibilidade psicossocial, viabilizando **Encontros** presenciais em pequenos grupos de **3 a 8 Membros** em **Locais Verificados** públicos e comerciais seguros da comunidade (como cafés tranquilos, centros culturais, bibliotecas e parques urbanos no Distrito Federal).

A solução elimina a sobrecarga cognitiva e as barreiras logísticas de marcar encontros:

- **Interpretação de Intenção e "Vibe" (Texto e Voz):** Modelos de Linguagem (**DeepSeek**) interpretam **Intenções de Encontro** em linguagem natural livre (ex.: *"quero um café calmo para conversar sobre livros"*), extraindo **Vibe**, preferências, **Tolerância Sensorial** e restrições de horários e **Acessibilidade Física** sem formulários cansativos. O texto livre (`raw_query`) é descartado imediatamente após o NLU em conformidade com o requisito **RNF02 (LGPD)**.
- **Recomendação e Ranqueamento Híbrido (RAG Geoespacial):** Combina busca vetorial semântica (`pgvector`, 768 dimensões) com filtros geoespaciais em tempo real (`PostGIS`) e **Hard Filters** eliminatórios (ADR-0002), aplicando score multi-fatorial ponderado por **Afinidade Temática** (similaridade vetorial), proximidade física, **Reputação Comunitária** ($0{,}4 \times \text{Google} + 0{,}6 \times \text{Membros do App}$) e compatibilidade de etiquetas OpenStreetMap.
- **Segurança, Zero Alucinação e Mediação Passiva (RNF01 & ADR-0003):** Todas as recomendações são ancoradas em dados reais de estabelecimentos ativos e verificados no OpenStreetMap (`osm_id` / `osm_type`), passam por auditoria obrigatória (*fail-closed*) antes da resposta final, contam com **Abstenção Segura** para pedidos fora de escopo ou inviáveis, e organizam **Slots de Pareamento** com **Check-in Final**, **Quórum Mínimo** (piso de 3 Membros), **Pauta Quebra-Gelo** e **Desistência Prévia** sem penalidade.

---

## 🏗️ Arquitetura de Alto Nível da Solução

A arquitetura do Bubbles integra camadas de interface (Web e Mobile), orquestração multiagente multimodal (**LangGraph**), pipeline de dados e busca híbrida (**PostgreSQL + PostGIS + pgvector**), além de observabilidade (**Langfuse** + trilha de auditoria em banco).

```mermaid
flowchart TD
    subgraph ClientLayer["1. Camada de Interface (Web & Mobile)"]
        WEB["Frontend Web<br/>React 19 + Vite + Tailwind<br/>(frontend/)"]
        MOB["App Mobile<br/>Expo / React Native<br/>(mobile/)"]
    end

    subgraph APILayer["2. Gateway & Backend REST (PR #22 + feat/deploy-iac)"]
        CADDY["Caddy Reverse Proxy / HTTPS<br/>(deploy/Caddyfile)"]
        API["API FastAPI + Auth JWT + Logs<br/>(backend/app/)"]
        STT["Transcrição Local STT<br/>faster-whisper (audio_input.py)"]
    end

    subgraph AgentLayer["3. Workflow Multiagente Multimodal (orchestrator/)"]
        GRAPH["Orquestrador LangGraph (graph.py)<br/>Estado compartilhado + _guard + RNF02 scrub"]
        NLU["NLU Agent (LLM - nlu_agent.py)<br/>Texto livre -> StructuredRequest (Contrato 2)"]
        RET["Nó Retrieval (retrieval_factory.py)<br/>RetrievalAgent (LLM tool use) + fallback RetrievalPipeline"]
        TOOLS["Ferramentas de Busca (retrieval_tools.py)<br/>resolver_regiao · listar_categorias · buscar_lugares · validar_candidatos"]
        GATE["Gate de Auditoria (retrieval_gate.py + EvidenceValidator)<br/>RNF01 · Hard Filters · Integridade matemática (Contrato 4)"]
        COM["Communication Agent (LLM - communication_agent.py)<br/>Verificação factual + fallback determinístico"]
        TTS["Síntese de Voz TTS (audio.py)<br/>OpenAI TTS -> fallback pyttsx3 / macOS say"]
    end

    subgraph DataLayer["4. Banco Vetorial, Geoespacial & Pipeline (data-pipeline/)"]
        PG["PostgreSQL + PostGIS + pgvector<br/>places (768d) · regioes · estabelecimentos<br/>evidencias_busca · evidencias_auditoria"]
        ETL["Pipeline OSM + Curadoria + Embeddings<br/>extract.py · transform.py · load.py · curadoria.sql<br/>gerar_embeddings.py · encontro.py"]
        AIRFLOW["Apache Airflow DAGs<br/>Agendamento/Quórum & Refresh OSM<br/>(PR #22)"]
    end

    subgraph ObsLayer["5. Serviços Externos & Observabilidade"]
        DS["DeepSeek API<br/>(deepseek-flash)"]
        LF["Langfuse Tracing & Evals<br/>(orchestrator/observabilidade.py)"]
        OSM["OpenStreetMap / Overpass API"]
    end

    WEB -->|"HTTPS / REST (/api/*)"| CADDY
    MOB -->|"HTTPS / REST (/api/*)"| CADDY
    CADDY --> API
    API -->|"Áudio para transcrição"| STT
    API -->|"Estado inicial"| GRAPH

    GRAPH --> NLU
    NLU -->|"intent_valid=true"| RET
    NLU -.->|"Fora de escopo, impossível<br/>ou clarification_needed"| COM
    RET --> TOOLS
    RET --> GATE
    GATE -->|"Reconsulta (até MAX_RETRIES=2)"| TOOLS
    GATE -->|"evidence_records aprovados"| COM
    COM --> TTS

    NLU -.->|"JSON Schema / Retry"| DS
    RET -.->|"Tool calling"| DS
    COM -.->|"Redação fundamentada"| DS

    TOOLS -->|"ST_DWithin + cosseno pgvector"| PG
    GATE -->|"Gravação fail-closed"| PG
    OSM -->|"Extração periódica"| ETL
    ETL -->|"Carga + Embeddings 768d"| PG
    AIRFLOW -.->|"Orquestra rotina"| ETL
    AIRFLOW -.->|"Quórum & lembretes"| PG

    GRAPH -.->|"Spans sem PII (RNF02)"| LF
    API -.->|"Tracing por rota"| LF
```

> **Nota sobre a consolidação de branches:** o núcleo multiagente (`orchestrator/`), o pipeline geoespacial/vetorial (`data-pipeline/`), a interface Web (`frontend/`) e o aplicativo Mobile (`mobile/`) já estão integrados na `main`. A API REST (`backend/`), as DAGs (`airflow/`), o `docker-compose.yml` e o `DEPLOY.md` chegam pelo PR #22 (`feat/backend-airflow`); o enriquecimento com avaliações do Google Places, pelo PR #24 (`feat/google-reviews`, empilhado sobre o #22). A entrada por voz via `faster-whisper`, o Caddy e a IaC de implantação (`deploy/`, `infra/`, `Makefile`, `tests/e2e/`) estão na branch `feat/deploy-iac`, construída sobre o #22.

---

## 🧰 Stack Tecnológica Consolidada

| Camada | Tecnologias e Modelos Utilizados |
| :--- | :--- |
| **Frontend Web** | React 19, TypeScript, Vite 8, Tailwind CSS 4 |
| **Aplicativo Mobile** | React Native, Expo (SDK 58), React Navigation, `expo-location`, `expo-notifications`, `expo-secure-store`, `AsyncStorage`, EAS Build |
| **Backend REST** *(PR #22)* | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, `psycopg` (pool PostgreSQL), autenticação JWT (`HS256`) + `scrypt` |
| **Orquestração Multiagente** | LangGraph (`StateGraph`), Pydantic v2 (`extra="forbid"` nos Contratos 2, 3 e 4) |
| **LLM** | DeepSeek (`deepseek-flash` via SDK `openai`, suporte a tool calling, modo `/beta` strict, retries e deadline real) |
| **RAG & Embeddings** | `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` (768 dimensões, distância de cosseno), busca híbrida geoespacial + semântica |
| **Banco Vetorial & Geoespacial** | PostgreSQL com extensões **PostGIS** (`ST_DWithin` em `geography`) e **pgvector** (`vector(768)`) |
| **Multimodalidade (Áudio)** | **TTS:** OpenAI TTS (`tts-1`) com fallback local (`pyttsx3` / macOS `say`) · **STT:** Web Speech API (Web) e `faster-whisper` / `expo-audio` *(em `feat/deploy-iac`)* |
| **Agendamento & ETL** | OpenStreetMap (Overpass API), Pandas, Shapely, `curadoria.sql` · Apache Airflow *(PR #22)* |
| **Observabilidade & Evals** | Langfuse (tracing hierárquico sem PII), logs estruturados Python, auditoria SQL persistida (`evidencias_busca`, `evidencias_auditoria`) |
| **Testes, CI & Infra** | `pytest`, Node benchmark (`scripts/eval_benchmark.js`), Playwright E2E *(em `feat/deploy-iac`)*, Docker & Docker Compose, GitHub Actions, Caddy, Terraform & Ansible *(em `feat/deploy-iac`)* |

---

## 📁 Estrutura do Repositório

```text
.
├── data-pipeline/                 # Pipeline ETL OSM, PostgreSQL (PostGIS + pgvector), busca híbrida e score
│   ├── db/                        # Dockerfile Postgres (PostGIS + pgvector) e schema.sql idempotente
│   ├── extract.py / transform.py / load.py / curadoria.sql
│   ├── extract_regioes.py / load_regioes.py / regioes.py
│   ├── gerar_embeddings.py        # Vetorização 768d (paraphrase-multilingual-mpnet-base-v2)
│   ├── busca.py / score.py        # Busca híbrida, Hard Filters (ADR-0002) e score ponderado
│   ├── encontro.py                # Slots de Pareamento, Quórum Mínimo, Pauta Quebra-Gelo e Zero-Turn
│   ├── setup_db.sh                # Sobe o Docker e popula o banco ponta a ponta
│   └── RUNBOOK.md                 # Runbook detalhado do pipeline de dados
├── orchestrator/                  # Orquestrador LangGraph (NLU -> Retrieval + Gate -> Communication + TTS)
│   ├── graph.py / state.py / contracts.py
│   ├── nlu_agent.py               # Agente NLU (LLM) com validação Pydantic e RNF02
│   ├── retrieval_agent.py / retrieval_pipeline.py / retrieval_factory.py
│   ├── retrieval_tools.py / retrieval_gate.py / validation_tool.py / evidence_store.py
│   ├── communication_agent.py / communication.py / audio.py
│   ├── llm_client.py / observabilidade.py
│   ├── tests/                     # Suíte pytest do orquestrador e agentes
│   └── README.md                  # Documentação do orquestrador
├── frontend/                      # Aplicação Web (React + Vite + Tailwind CSS)
│   ├── src/                       # Telas de Auth, Perfil Base, Descoberta, Auditoria Contrato 4 e Encontros
│   └── README.md                  # Guia de execução e arquitetura do frontend Web
├── mobile/                        # Aplicativo Mobile (React Native + Expo + EAS Build)
│   ├── src/                       # Telas nativas, navegação, AsyncStorage/SecureStore e recursos nativos
│   └── README.md                  # Guia de execução, recursos nativos e EAS Build
├── scripts/                       # Scripts de demonstração CLI, diagnóstico LLM e avaliação Langfuse
│   ├── demo_fluxo_completo.py     # Demonstração completa do grafo real (NLU -> Retrieval -> Gate -> Communication)
│   ├── demo_communication_audio.py
│   ├── run_orquestrador.py
│   └── avaliacao/                 # Scripts de experimento e benchmark
├── docs/                          # Documentação técnica, ADRs, relatórios e evidências de avaliação
│   ├── arquitetura_agentes.md     # Responsabilidades, contratos e garantias dos agentes
│   ├── arquitetura/diagramas.md   # Diagramas de arquitetura e jornada do Membro
│   ├── demo_fluxo_completo.md     # Relato de execução real de ponta a ponta
│   ├── adr/                       # ADRs 0001, 0002 e 0003
│   └── avaliacao/                 # Gabaritos, benchmarks e dashboard de avaliação
├── .github/workflows/eval.yml     # CI: benchmark Node + pytest do orquestrador
├── GLOSSARY.md                    # Linguagem ubíqua do domínio Bubbles
└── .env.example                   # Modelo de variáveis de ambiente
```

> O PR #22 (`feat/backend-airflow`) traz ainda `backend/` (API FastAPI), `airflow/` (DAGs de quórum e atualização OSM), `docker-compose.yml` e `DEPLOY.md`; a branch `feat/deploy-iac` acrescenta `deploy/` (Caddy + Compose de produção), `infra/` (Terraform + Ansible para Azure), `tests/e2e/` e `Makefile`.

---

## 🚀 Instruções para Execução e Implantação

### Pré-requisitos
- **Docker** e **Docker Compose**
- **Python 3.11+** (recomendado 3.12)
- **Node.js 20+** e **npm**
- Chaves de API (opcionais para execução em modo determinístico/fallback): `DEEPSEEK_API_KEY`, `OPENAI_API_KEY` (TTS) e `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY`.

### 1. Configuração das Variáveis de Ambiente

```bash
# Raiz (orquestrador, DeepSeek, Langfuse, TTS)
cp .env.example .env

# Pipeline de dados / PostgreSQL
cp data-pipeline/.env.example data-pipeline/.env
```

Preencha ao menos `DB_PASSWORD` em `data-pipeline/.env` e, para execução com os agentes LLM completos, `DEEPSEEK_API_KEY` no `.env` da raiz.

### 2. Banco Vetorial e Pipeline de Dados (`PostgreSQL + PostGIS + pgvector`)

O script [data-pipeline/setup_db.sh](data-pipeline/setup_db.sh) sobe o container Docker (`bubbles-db`), aplica o [schema.sql](data-pipeline/db/schema.sql), carrega estabelecimentos e regiões do DF a partir do OpenStreetMap, executa a curadoria e gera os embeddings de 768 dimensões (idempotente):

```bash
cd data-pipeline
./setup_db.sh
cd ..
```

Para detalhes sobre carga manual, deduplicação e parâmetros do banco, consulte [data-pipeline/RUNBOOK.md](data-pipeline/RUNBOOK.md).

### 3. Orquestrador Multiagente e Demonstrações CLI

```bash
python3 -m venv .venv
source .venv/bin/activate        # No Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r orchestrator/requirements.txt

# Demonstração completa em texto livre (NLU LLM -> Retrieval LLM -> Gate -> Communication + TTS)
python scripts/demo_fluxo_completo.py "Quero um café calmo e acessível para cadeirante na Asa Sul, de manhã, para ler"

# Demonstração sem LLM no Retrieval (modo determinístico)
python scripts/demo_fluxo_completo.py "Quero um café na Asa Sul" --modo deterministic

# Demonstração isolada de síntese de áudio (TTS) sem precisar de banco nem chave LLM
python scripts/demo_communication_audio.py

# Executar testes unitários do orquestrador (testes de banco são pulados sem Postgres ativo)
LANGFUSE_TRACING_ENABLED=false pytest orchestrator/tests -q -rs
```

### 4. Interface Web (`frontend/`)

```bash
cd frontend
npm install
npm run dev          # Servidor de desenvolvimento Vite em http://localhost:5173
```

Para checagem de tipos e build de produção (`dist/`):

```bash
npm run typecheck
npm run build
```

Consulte [frontend/README.md](frontend/README.md) para variáveis de ambiente (`VITE_API_BASE_URL`), rotas consumidas e fluxos de tela.

### 5. Aplicativo Mobile (`mobile/`)

```bash
cd mobile
cp .env.example .env # Ajuste EXPO_PUBLIC_API_BASE_URL para a URL acessível da API
npm install
npm start            # Inicia Metro / Expo (use npm run android, npm run ios ou Expo Go)
npm run typecheck
```

Consulte [mobile/README.md](mobile/README.md) para detalhes sobre recursos nativos e geração de builds (`.apk`, `.aab`, `.ipa`) via **EAS Build**.

### 6. Implantação Integrada (Docker Compose + Produção Azure)

A implantação unificada ponta a ponta (PostgreSQL + API FastAPI + Apache Airflow + Caddy HTTPS + Web estático + Terraform/Ansible na Azure) usa o `docker-compose.yml` e o `DEPLOY.md` do PR #22 mais `deploy/docker-compose.prod.yml`, `deploy/Caddyfile` e `Makefile` da branch `feat/deploy-iac`. Em resumo, após o merge desses dois na `main`:

```bash
# Ambiente local completo containerizado
docker compose up -d --build

# Suíte E2E automatizada (Postgres + API + seed + pytest + Playwright Web/Expo)
make e2e

# Provisionamento e deploy em VM Azure
make infra && make deploy && make seed
```

---

## 🛡️ Monitoramento, Tratamento de Erros e Qualidade

- **Observabilidade (Langfuse & Rastreabilidade):** `orchestrator/observabilidade.py` cria traces hierárquicos (`pedido` → `no.*` → `tool.*`, `gate.auditar`, `llm.chat`) com contagem de tokens e latência. Por padrão (**RNF02**), o conteúdo das mensagens ao LLM não é enviado ao Langfuse. Toda busca e decisão do gate é persistida no PostgreSQL em `evidencias_busca` e `evidencias_auditoria` ligadas por `consulta_id`.
- **Tratamento de Erros e Degradação Graciosa:**
  - **Fail-closed na auditoria (RNF01):** se a gravação de evidências no banco falhar ou o `EvidenceValidator` reprovar os candidatos mesmo após reconsultas (`MAX_RETRIES=2`), o sistema aciona **Abstenção Segura**.
  - **Fallbacks de LLM e Áudio:** indisponibilidade ou erro do DeepSeek no `RetrievalAgent` cai automaticamente no `RetrievalPipeline` determinístico; falha no `CommunicationAgent` cai no formatador determinístico; falha no TTS (`OpenAI TTS` → `pyttsx3` / `say`) preserva a entrega da resposta textual sem quebrar o grafo (`_guard` em `orchestrator/graph.py` assegura `FALLBACK_MESSAGE` em exceções inesperadas).
- **Validação Automática (CI):** `.github/workflows/eval.yml` executa `node scripts/eval_benchmark.js` e `pytest orchestrator/tests` a cada push/PR na `main`.

---

## 📚 Índice de Documentação Técnica

- [GLOSSARY.md](GLOSSARY.md) — Vocabulário ubíquo e termos oficiais do domínio Bubbles.
- [docs/arquitetura_agentes.md](docs/arquitetura_agentes.md) — Arquitetura detalhada do grafo LangGraph, contratos e garantias RNF01/RNF02.
- [docs/arquitetura/diagramas.md](docs/arquitetura/diagramas.md) — Diagramas de arquitetura do sistema e jornada completa do Membro.
- [docs/demo_fluxo_completo.md](docs/demo_fluxo_completo.md) — Execução real comentada de ponta a ponta (caminho feliz, abstenções e esclarecimentos).
- [docs/p1_contratos_llm_demonstracao.md](docs/p1_contratos_llm_demonstracao.md) — Especificação dos Contratos 2, 3 e 4.
- [docs/adr/0001-rag-vetorial-sem-clusters.md](docs/adr/0001-rag-vetorial-sem-clusters.md) · [ADR-0002](docs/adr/0002-privacidade-barreiras-e-hard-filters.md) · [ADR-0003](docs/adr/0003-mediacao-passiva-e-quorum-seguro.md) — Registros de Decisão Arquitetural.
- [orchestrator/README.md](orchestrator/README.md) · [data-pipeline/RUNBOOK.md](data-pipeline/RUNBOOK.md) · [frontend/README.md](frontend/README.md) · [mobile/README.md](mobile/README.md) — Guias específicos por módulo.

---

## 👥 Integrantes da Equipe

| Foto | Nome | GitHub |
| :---: | :--- | :--- |
| <img src="https://github.com/Marjoriemitzi.png" width="60" height="60" style="border-radius: 50%;" alt="Marjorie Mitzi" /> | **Marjorie Mitzi** | [@Marjoriemitzi](https://github.com/Marjoriemitzi) |
| <img src="https://github.com/Ruan-Carvalho.png" width="60" height="60" style="border-radius: 50%;" alt="Ruan Carvalho" /> | **Ruan Carvalho** | [@Ruan-Carvalho](https://github.com/Ruan-Carvalho) |
| <img src="https://github.com/sammiess2.png" width="60" height="60" style="border-radius: 50%;" alt="Samara" /> | **Samara** | [@sammiess2](https://github.com/sammiess2) |
| <img src="https://github.com/yanrdgs-dev.png" width="60" height="60" style="border-radius: 50%;" alt="Yan Santos" /> | **Yan Santos** | [@yanrdgs-dev](https://github.com/yanrdgs-dev) |
| <img src="https://github.com/wincsSI.png" width="60" height="60" style="border-radius: 50%;" alt="Wingrid Silva" /> | **Wingrid Silva** | [@wincsSI](https://github.com/wincsSI) |
