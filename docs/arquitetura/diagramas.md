# Diagramas de Arquitetura e Jornada do Membro

Este documento apresenta a especificação visual e técnica da arquitetura do **Bubbles** e da jornada ponta a ponta do **Membro** na busca por **Encontros** presenciais seguros (grupos de **3 a 8 Membros** em **Locais Verificados**).

Conforme definido nos registros de decisão arquitetural ([ADR-0001](../adr/0001-rag-vetorial-sem-clusters.md), [ADR-0002](../adr/0002-privacidade-barreiras-e-hard-filters.md) e [ADR-0003](../adr/0003-mediacao-passiva-e-quorum-seguro.md)), o sistema utiliza **RAG vetorial e geoespacial em tempo real** (`pgvector` + `PostGIS`), sem clusterização estática em lote, com **Hard Filters** eliminatórios e **Abstenção Segura**.

---

## 1. Diagrama de Arquitetura de Alto Nível

```mermaid
flowchart TD
    subgraph ClientLayer["Camada de Interface (Cliente)"]
        WEB["Frontend Web (frontend/)<br/>React 19 + Vite 8 + Tailwind CSS 4<br/>• Perfil Base e Zero-Turn<br/>• Intenção de Encontro por texto ou voz<br/>• Auditoria Contrato 4 e Encontros"]
        MOB["App Mobile (mobile/)<br/>Expo / React Native<br/>• Geolocalização e Notificações<br/>• Persistência local segura (RNF02)<br/>• Fluxo completo de Encontro"]
    end

    subgraph GatewayLayer["Camada de API & Orquestração (FastAPI + LangGraph)"]
        API["API REST FastAPI + Caddy<br/>(branch feat/deploy-iac)<br/>• Auth JWT, Perfil Base e Encontros<br/>• STT local (faster-whisper)<br/>• Logs estruturados + Tratamento de erros"]
        ORQ["Orquestrador LangGraph (orchestrator/)<br/>• NLU Agent (DeepSeek -> Contrato 2)<br/>• Descarte imediato de raw_query (RNF02)<br/>• Retrieval Agent (LLM tool use) + fallback Pipeline<br/>• RetrievalGate + EvidenceValidator (RNF01)<br/>• Communication Agent (LLM) + Áudio TTS"]
    end

    subgraph AILayer["Camada de Modelos & Observabilidade"]
        LLM["DeepSeek LLM (deepseek-flash)<br/>• Interpretação NLU + Guardrails<br/>• Estratégia de busca (tool calling)<br/>• Redação fundamentada nas evidências"]
        EMB["Embeddings Multilíngues<br/>paraphrase-multilingual-mpnet-base-v2<br/>• Vetores normalizados de 768 dimensões"]
        LF["Langfuse Observability<br/>• Traces por pedido, nó, tool e LLM<br/>• Sem conteúdo PII por padrão (RNF02)"]
    end

    subgraph StorageLayer["Camada de Armazenamento Unificado (PostgreSQL)"]
        DB_GEO["PostGIS + pgvector<br/>• places (4.527+ Locais Verificados, vector 768d)<br/>• regioes (RAs, bairros e quadras do DF)<br/>• ST_DWithin() + distância de cosseno"]
        DB_AUD["Rastreabilidade & Encontros<br/>• evidencias_busca (parâmetros e retorno)<br/>• evidencias_auditoria (Contrato 4)<br/>• Tabelas de Membros e Slots (feat/deploy-iac)"]
    end

    subgraph IngestionPipeline["Pipeline de Ingestão e Automação (data-pipeline/)"]
        OSM["OpenStreetMap / Overpass API<br/>(amenity, wheelchair, opening_hours, tags)"]
        CLEAN["Pipeline ETL & Curadoria<br/>• extract.py -> transform.py -> load.py<br/>• curadoria.sql + gerar_embeddings.py<br/>• encontro.py (Slots, Quórum e Pauta Quebra-Gelo)"]
        AIRFLOW["Apache Airflow (feat/deploy-iac)<br/>• Quórum Mínimo e lembretes (*/5 min)<br/>• Atualização periódica OSM"]
    end

    WEB <-->|"HTTPS / REST (/api/*)"| API
    MOB <-->|"HTTPS / REST (/api/*)"| API
    API -->|"Invoca fluxo e valida contratos"| ORQ
    ORQ <-->|"Chat / Tool calling"| LLM
    ORQ <-->|"Vetorização de consulta"| EMB
    ORQ -->|"Busca híbrida e auditoria fail-closed"| DB_GEO
    ORQ -->|"Grava rastros (consulta_id)"| DB_AUD
    ORQ -.->|"Tracing sem PII"| LF
    API -.->|"Tracing de rotas"| LF

    OSM -->|"Extração periódica"| CLEAN
    CLEAN -->|"Gera vetores 768d"| EMB
    CLEAN -->|"Popula catálogo verificado"| DB_GEO
    AIRFLOW -.->|"Agenda rotinas"| CLEAN
    AIRFLOW -.->|"Verifica Quórum e No-Show"| DB_AUD
```

---

## 2. Jornada Completa do Membro (Ponta a Ponta)

O fluxo abaixo ilustra o percurso completo na aplicação: desde a configuração do **Perfil Base** até a escolha do **Local Verificado**, alocação no **Slot de Pareamento** e avaliação pós-**Encontro**.

```mermaid
flowchart TD
    U(["Membro"]) --> CAD["1. Ingresso & Perfil Base<br/>• Interesses e estilo de conversa<br/>• Acessibilidade Física (cadeira de rodas)<br/>• Tolerância Sensorial (baixo / moderado / indiferente)"]

    CAD --> CHOOSE{"2. Modo de Descoberta"}

    CHOOSE -->|"Zero-Turn (sem digitar)"| PASSIVE["3A. Sugestões Prontas (3 categorias)<br/>• Filtragem por Perfil Base e proximidade<br/>• Garantia de Acessibilidade Física"]
    PASSIVE --> SLOT

    CHOOSE -->|"Texto livre ou Voz"| ACTIVE["3B. Intenção de Encontro<br/>Ex.: 'Quero um café calmo na Asa Sul<br/>para conversar sobre livros'"]
    ACTIVE --> NLU["4. NLU Agent (DeepSeek -> Contrato 2)<br/>• Extrai atividade, Vibe, região, turno e barreiras<br/>• Descarta raw_query após extração (RNF02)"]

    NLU --> CHECK_SCOPE{"Pedido válido e claro?"}
    CHECK_SCOPE -->|"Fora de escopo / Impossível"| ABSTAIN["Abstenção Segura<br/>• Recusa transparente (ex.: frete ou critério inexistente)<br/>• Sugestão de ajuste do pedido"]
    CHECK_SCOPE -->|"Ambíguo (clarification_needed)"| CLARIFY["Pergunta de Esclarecimento<br/>• Pede confirmação antes de buscar"]
    CHECK_SCOPE -->|"intent_valid = true"| CONFIRM_INTENT["5. Confirmação do Pedido na UI<br/>• Membro revisa ou ajusta filtros extraídos"]

    CONFIRM_INTENT --> RAG_SEARCH["6. Retrieval Híbrido (RAG + Tool Use)<br/>• resolver_regiao() na tabela regioes<br/>• PostGIS ST_DWithin + pgvector cosseno<br/>• Hard Filters eliminatórios (ADR-0002)"]

    RAG_SEARCH --> GATE{"7. Gate de Auditoria (RNF01)<br/>EvidenceValidator"}
    GATE -->|"Reprovado (ex.: horário/barreira)<br/>e retry < 2"| REQUERY["Reconsulta com Hard Filters<br/>• Exclui place_id reprovado e refaz busca"]
    REQUERY --> GATE
    GATE -->|"Sem candidatos ou esgotado"| ABSTAIN
    GATE -->|"Aprovado + gravado no Postgres"| COM["8. Communication Agent + TTS<br/>• Redige resposta apenas com fatos auditados<br/>• Gera áudio opcional (OpenAI TTS / voz local)"]

    COM --> TOP3["9. Top-3 Locais Verificados<br/>• Decomposição do score (Contrato 4)<br/>• Link oficial do OpenStreetMap"]
    TOP3 --> SLOT["10. Slot de Pareamento (3 a 8 Membros)<br/>• Agrupamento por Local Verificado, turno e afinidade"]

    SLOT --> CHECKIN["11. Check-in Final (30 a 60 min antes)<br/>• Quórum Mínimo >= 3 Membros confirmados<br/>• Desistência Prévia isenta de penalidade<br/>• Liberação da Pauta Quebra-Gelo (3 tópicos)"]
    CHECKIN -->|"Quórum < 3"| CANCEL["Cancelamento preventivo (cancelado_quorum)"]
    CHECKIN -->|"Quórum >= 3"| MEET["12. Encontro Presencial<br/>em Local Verificado"]

    MEET --> FEEDBACK["13. Avaliação Pós-Encontro<br/>• Satisfação, segurança e presença efetiva<br/>• Atualiza Reputação Comunitária e No-Show"]
```

---

## 3. Decisões Arquiteturais e Fórmula de Score

1. **RAG Vetorial em Tempo Real sem Clusters ([ADR-0001](../adr/0001-rag-vetorial-sem-clusters.md)):**
   - A clusterização estática em lote foi descartada para evitar obsolescência de grupos e *race conditions*. As recomendações combinam vetores de 768 dimensões no `pgvector` e filtros espaciais no `PostGIS` sob demanda.
2. **Privacidade e Hard Filters ([ADR-0002](../adr/0002-privacidade-barreiras-e-hard-filters.md)):**
   - **RNF02 (LGPD):** `raw_query` é zerado logo após o NLU (`_scrub_raw_query` em `orchestrator/graph.py`) e não é persistido no banco nem enviado ao Langfuse por padrão.
   - **Acessibilidade Física:** quando exigida, aceita exclusivamente estabelecimentos com `wheelchair=yes` explícito no OpenStreetMap.
   - **RNF01 (Zero Alucinação):** detalhes completos do protocolo de auditoria estão em [arquitetura_agentes.md](../arquitetura_agentes.md).
3. **Mediação Passiva e Quórum Seguro ([ADR-0003](../adr/0003-mediacao-passiva-e-quorum-seguro.md)):**
   - Encontros ocorrem apenas em **Locais Verificados** com grupos de **3 a 8 Membros** e **Quórum Mínimo** de 3 confirmações no **Check-in Final**, evitando encontros 1-a-1 ou salas vazias.
4. **Fórmula de Score Multi-Fatorial (`data-pipeline/score.py`):**
   - Cada candidato recebe uma pontuação de $0$ a $1$ auditada matematicamente pelo `EvidenceValidator`:

   $$\text{Score}_{\text{total}} = 0{,}40 \cdot S_{\text{vetorial}} + 0{,}25 \cdot S_{\text{distância}} + 0{,}15 \cdot S_{\text{reputação}} + 0{,}20 \cdot S_{\text{compatibilidade}}$$

   - Onde a **Reputação Comunitária** pondera notas externas e vivência dos Membros no aplicativo (com valor neutro $0{,}5$ quando ausente):

   $$\text{Nota}_{\text{reputação}} = 0{,}4 \times \text{Google} + 0{,}6 \times \text{Membros do App}$$
