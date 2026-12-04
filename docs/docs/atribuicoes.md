Pessoa 1: Arquitetura, contratos, interpretação e documentação
Congelar na primeira semana os formatos: registro de local, estrutura do pedido, resultado da recuperação e registro de evidência.
Vocabulário controlado e interpretação do pedido pelo LLM, com validação de esquema e pergunta de esclarecimento.
Diagrama de arquitetura e documentação do pipeline de ingestão.
Integração e RUNBOOK.
Pronto quando: diagrama e pipeline batem com o que foi implementado, e o pedido vira estrutura válida.
Pessoa 2: Base curada e unidade de recuperação
Executar a auditoria do OSM no DF (o documento que já temos) e carregar os dados.
Limpeza e deduplicação; regras de união de ponto e polígono; tratamento de locais sem nome.
Montar a tabela curada com proveniência e o dicionário de dados.
Escrever a descrição da unidade de recuperação (o equivalente adaptado do chunking).
Montar o conjunto de referência de 20 a 30 locais conhecidos, com anotação do grupo.
Pronto quando: a tabela curada é reproduzível, o dicionário está completo e a descrição justifica as regras de unidade.
Pessoa 3: Vetores, regras e clusters
Definir a lista de dimensões e a tabela de regras (versionada, com justificativa de cada linha).
Medidas geométricas no PostGIS e cálculo do vetor do local, com indicador de confiança por dimensão.
Clusterização dos locais e nomeação dos grupos.
Escrever a descrição da estratégia de embeddings (a versão adaptada) e a análise de sensibilidade dos pesos.
Validar os vetores contra o conjunto de referência.
Pronto quando: todos os locais têm vetor e cluster, e a validação mostra a concordância com o julgamento do grupo.
Pessoa 4: Banco vetorial, recuperação e resposta fundamentada
Esquema no PostgreSQL com PostGIS e pgvector, índices (espacial, de etiquetas e, se quiserem, HNSW comparado com busca exata).
Ferramenta de recuperação determinística: filtros, similaridade, score e decomposição, com relaxamento progressivo.
Gerador fundamentado: recebe só os registros recuperados, cita os locais, verifica que todo local citado está na lista e se abstém quando falta evidência.
Geração do registro de evidências.
Pronto quando: uma consulta devolve top-k com score explicável e uma resposta cuja citação é verificável.
Pessoa 5: Avaliação e demonstração
Conjunto de teste de 30 a 50 pedidos, escrito antes de ajustar o sistema, com os locais aceitáveis para cada um, definidos por critérios escritos. Inclua pedidos ambíguos, sem resultado e fora do escopo.
Métricas de recuperação: recall@k, precision@3 e MRR.
Métricas de fundamentação: proporção de afirmações sustentadas pelos registros, locais citados que existem (meta: 100%) e abstenção correta.
Métricas de rastreabilidade: campos do registro de evidência completos e links válidos.
Comparações: só tipo e distância, similaridade sem clusters, pesos iguais, e o sistema completo.
Script de demonstração (consulta, recuperação, resposta e evidência) e o relatório.
Pronto quando: os experimentos estão documentados e a demonstração roda de ponta a ponta.
