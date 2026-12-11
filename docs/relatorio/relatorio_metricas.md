# Bubbles: métricas dos modelos e das avaliações (base para os slides)

**Data:** 11/12/2026 · **Para:** equipe do Grupo 10 (TIC-IA) · **Uso:** fonte única dos números para a apresentação

Este relatório junta, num lugar só:

1. o eval comparativo **DeepSeek (`deepseek-flash`) x Qwen 2.5 7B x Qwen 2.5 14B** nos quatro agentes com LLM;
2. os experimentos registrados no **Langfuse** (datasets, runs e scores: P@3, nDCG@3, golden do NLU e do Communication);
3. as avaliações da busca e do pareamento (LLM-as-a-judge, convergência, slot aberto);
4. latência, concorrência e custo.

Cada número tem a fonte no repositório (seção 11). Leia a seção 10 (limites) antes de colocar um número no slide.

> **Sobre o Langfuse:** os números abaixo são os que os scripts de avaliação gravaram no Langfuse e no repositório
> (`docs/avaliacao/...` e o histórico do git). Esta sessão não tinha as chaves do Langfuse, então nada foi lido ao vivo do
> painel. Se alguém quiser um print do painel para o slide, os nomes dos datasets e dos runs estão na seção 7.

---

## 0. O que significam as métricas

Quase todas as notas vão de **0 a 1** (1 = 100%). A coluna "Bom é" diz se o desejável é o valor alto ou baixo.
"Em código" quer dizer que a métrica é calculada por regra, sem LLM; "juiz" quer dizer que um LLM (o DeepSeek, com
temperatura 0 e rubrica fechada de 1 a 5, convertida para 0 a 1) deu a nota.

### Confiabilidade e custo (todos os agentes)

| Métrica | O que mede | Como é calculada | Bom é |
|---|---|---|---|
| **Caiu no fallback** | Quantas vezes o modelo falhou e o sistema respondeu pelo caminho sem LLM (extrator, pipeline determinístico, formatador ou regra fixa) | Contagem de casos | baixo (0 é o ideal) |
| **Aprovado na 1ª tentativa** | Fração das saídas do LLM que passaram na verificação de primeira, sem precisar pedir de novo | Em código | alto |
| **Erros (JSON/contrato inválido)** | Saídas que não seguiram o formato exigido (o "contrato" entre agentes) | Em código | baixo |
| **Segundos por pedido / busca / resposta** | Tempo de parede de uma chamada ou etapa | Cronômetro | baixo |
| **Pedido completo** | Soma do tempo das 4 etapas (NLU, busca, destaque e resposta) para uma pessoa | Soma | baixo |
| **Tokens de entrada / saída** | Tamanho do texto enviado ao modelo e do texto gerado (≈ custo) | Contado pela API ou pelo Ollama | baixo |
| **Cache de prompt** | Parte da entrada que o provedor reaproveita de chamadas anteriores (cobrada mais barato) | `prompt_cache_hit_tokens` da API | alto |
| **Chamadas ao LLM por busca** | Quantos passos o agente de busca deu no loop de tools | Contagem | baixo, desde que acerte |

### NLU (interpretação do pedido)

| Métrica | O que mede | Bom é |
|---|---|---|
| **Ação certa** | Se o NLU decidiu certo entre **recomendar**, **abster** (pedido fora de escopo ou impossível) e **clarificar** (pedido vago demais) | alto |
| **Exatidão dos campos** | Média de acertos nos campos cobrados do caso (região, raio, ruído, turno, cadeira de rodas, idoso, pet) | alto |
| **Categoria do núcleo** | Se previu ao menos uma categoria de lugar que atende o centro do pedido (ex.: "café" num pedido de café) | alto |
| **Precisão das categorias** | Fração das categorias previstas que estão entre as aceitas | alto |
| **Região / Turno / Cadeira de rodas / Raio / Ruído / Pet / Idoso** | Acerto campo a campo, comparado com o gabarito | alto |
| **Válido** | Se a saída passou no contrato (formato e valores permitidos) | alto |

### Communication (texto final ao usuário)

| Métrica | O que mede | Tipo | Bom é |
|---|---|---|---|
| **Fundamentada** | Se todo lugar, link e distância do texto bate com as evidências da busca, sem nada inventado (requisito **RNF01**, zero alucinação) | em código | alto (tem que ser 1) |
| **Avisos obrigatórios** | Se o texto traz os avisos exigidos (ex.: "horário não confirmado", "o raio foi ampliado") | em código | alto |
| **Lugares na ordem** | Se cita todos os lugares, na ordem do ranking | em código | alto |
| **Concisão** | Se fica em até ~150 palavras | em código | alto |
| **Abertura direta** | Se começa direto, sem saudação ou introdução | em código | alto |
| **Usou LLM** | 1 se o texto veio do modelo; 0 se caiu no formatador | em código | alto |
| **Similaridade com a referência** | Quão parecido é com uma resposta de referência escrita à mão (cosseno entre os embeddings dos dois textos) | embeddings | alto |
| **Juiz: fidelidade** | Se só afirma o que está nos fatos | juiz | alto |
| **Juiz: cobertura** | Se cobre todos os lugares com distância, motivo e link | juiz | alto |
| **Juiz: avisos / tom / clareza** | Se avisa o necessário, se o tom combina com o perfil da pessoa e se é fácil de entender (inclusive lido em voz alta) | juiz | alto |
| **Juiz: média** | Média das notas do juiz acima | juiz | alto |
| **Juiz vs. referência** | Comparação direta com a referência: pior = 0, igual = 0,5, melhor = 1 | juiz | 0,5 já é "tão bom quanto" |

### Busca (Retrieval)

| Métrica | O que mede | Tipo | Bom é |
|---|---|---|---|
| **P@3 (Precision@3)** | Dos 3 lugares entregues, que fração é relevante (grau ≥ 1 no gabarito). Ex.: 2 bons em 3 = 0,67 | em código, contra o gabarito | alto |
| **nDCG@3** | Qualidade da **ordem** dos 3 lugares, com relevância graduada (2 = atende o núcleo, 1 = parcial ou não confirmado, 0 = não atende). Vale 1 quando os melhores lugares conhecidos vêm primeiro; pune lugar bom em posição ruim | em código, contra o gabarito | alto |
| **Gabarito (rótulos)** | Lista de lugares reais do OSM com nota 0, 1 ou 2 para cada pedido de teste | – | – |
| **Cobertura de rótulos** | Fração dos lugares entregues que têm rótulo no gabarito (lugar sem rótulo conta como 0 no P@3) | em código | alto |
| **Dentro do raio** | Fração dos lugares entregues dentro da distância pedida | em código | alto |
| **Tem resultado** | Fração dos pedidos com pelo menos um lugar entregue | em código | alto |
| **Acessibilidade exigida** | Quando o pedido exige cadeira de rodas, se todos os lugares têm `wheelchair=yes` no OSM | em código | alto (tem que ser 1) |
| **Violações de restrição entregues** | Lugares entregues que contrariam uma exigência do pedido | em código | baixo (0) |
| **Evidência completa** | Se cada lugar tem link do OSM e o score se decompõe certinho nos fatores | em código | alto |
| **Aprovado na 1ª rodada** | Se o gate de auditoria aprovou os candidatos sem precisar refazer a busca | em código | alto |
| **Juiz: sem violação** | Se o juiz não viu restrição violada (acessibilidade, ruído, região, horário, categoria) | juiz | alto |
| **Juiz: intenção atendida / pedido / perfil / conjunto** | Se a interpretação foi fiel, se cada lugar combina com o pedido e com o perfil, e se o trio de lugares é útil | juiz | alto |
| **Média ± dp** | Média das repetições e o **desvio-padrão** (quanto o resultado varia entre execuções iguais) | estatística | dp baixo = estável |

### Group Agent e pareamento

| Métrica | O que mede | Bom é |
|---|---|---|
| **Destaque aprovado na 1ª** | Se o texto curto que destaca um card passou na verificação | alto |
| **Destacou o card com gente no slot** | Se escolheu destacar o lugar onde já há pessoas esperando (2 pessoas plantadas no 2º card) | alto |
| **Pauta aprovada na 1ª** | Se a Pauta Quebra-Gelo do grupo passou na verificação | alto |
| **Mesma frase: top-1 igual** | Estabilidade: a mesma frase, rodada de novo, traz o mesmo 1º lugar | alto |
| **Grupo de 3 entre 5** | Em simulações com 5 pessoas pedindo a mesma coisa de jeitos diferentes, a chance de 3 caírem no mesmo **slot** (local + dia + turno), que é quando o encontro se forma | alto |
| **1º card mudou** | Com o sinal de grupo em formação, com que frequência o 1º lugar da lista mudou | baixo, com o grupo de 3 subindo |

### Métricas dos benchmarks iniciais (semanas 2 e 3)

| Métrica | O que mede | Bom é |
|---|---|---|
| **Locais citados que existem** | Fração dos lugares citados que existem de fato no catálogo (o inverso mede alucinação) | alto |
| **Fundamentação** | Fração das afirmações sobre os lugares sustentadas pelos dados | alto |
| **Abstenção correta** | Se o sistema se recusou a recomendar quando devia (pedido impossível ou fora de escopo, ex.: frete de mudança) | alto |

---

## 1. Números para o slide (resumo)

| Mensagem | Número | Fonte |
|---|---|---|
| Pedido completo de uma pessoa (NLU → busca → grupo → resposta) | **~8 s** DeepSeek · ~58 s Qwen 7B · ~125 s Qwen 14B | ADR-0004 |
| Respostas que caíram no fallback (Communication, 17 casos) | **0** DeepSeek · 1 Qwen 14B · **14** Qwen 7B | comparativo |
| Buscas que caíram no fallback (12 pedidos) | **0/12** DeepSeek · 3/12 Qwen 14B · 5/12 Qwen 7B | comparativo |
| NLU: ação certa (recomendar / abster / clarificar), 30 pedidos | **1,00** DeepSeek · 1,00 Qwen 14B · 0,90 Qwen 7B | comparativo |
| Communication: nota do juiz LLM | **0,98** DeepSeek · 0,95 Qwen 14B · 0,80 Qwen 7B | comparativo |
| Custo por busca no DeepSeek | **~US$ 0,0006** (~80% do prompt vem do cache) | ADR-0004 |
| Custo por encontro (3 a 8 pessoas) | **~US$ 0,002 a 0,005** | ADR-0004 |
| Uma VM com GPU (T4) por mês | ~US$ 384 = **~640 mil buscas** no DeepSeek | ADR-0004 |
| 4 pedidos simultâneos no Qwen 14B (só o NLU) | o último espera **132 s** (Ollama atende em fila) | concorrência |
| Busca (Langfuse, 15 casos): pipeline x agente LLM | P@3 0,756 x 0,741 a 0,785 · nDCG@3 0,621 x 0,640 a 0,697 | Fase F |
| Golden do Communication: prompt v1 → v3 | juiz 0,92 → **0,99** · similaridade 0,85 → 0,95 | golden |
| Pareamento: 5 pessoas, mesmo desejo e região | grupo de 3 formado em **98% a 100%** das simulações | busca/convergência |
| Locais inventados (alucinação) entregues ao usuário | **0** em todos os evals (todo local vem do OSM e passa pelo gate) | vários |

**Decisão:** o Bubbles usa o **DeepSeek** nos quatro agentes. O motivo principal é custo, concorrência e
orquestração; o eval de qualidade confirma (seção 6).

---

## 2. O que foi comparado

| | |
|---|---|
| Modelos | `deepseek-flash` (API, thinking desligado) · `qwen2.5:7b` e `qwen2.5:14b` (Ollama, quantização Q4_K_M, `num_ctx` 16384) |
| Máquina do Qwen | Apple M4 com 24 GB (GPU Metal), a máquina que serviria o túnel SSH até a VM |
| Produção | VM Azure B2as_v2 (2 vCPU, 8 GiB, sem GPU), North Central US |
| Agentes avaliados | NLU, Retrieval com tools, Group Agent e Communication |
| Juiz | sempre o DeepSeek, para os três modelos. As métricas principais (fallback, fundamentação, raio, contrato) são verificadas **em código**, sem juiz |
| Data / commit | 10/12/2026, commit `8a6064f` |
| Script | `python scripts/avaliacao/comparar_modelos.py --modelos deepseek-flash,qwen2.5:7b,qwen2.5:14b` |

O fluxo de uma busca, que explica por que latência e concorrência pesam tanto:

```
NLU (1 chamada) -> Retrieval com tools (4 a 5 chamadas, prazo de 60 s) -> Group Agent (1) -> Communication (1)
                                                       + Pauta Quebra-Gelo (1 por grupo, 30 min antes do encontro)
```

---

## 3. Resultados por agente: DeepSeek x Qwen 7B x Qwen 14B

### 3.1 NLU (interpretação do pedido): 30 pedidos do golden

| Métrica | DeepSeek | Qwen 14B | Qwen 7B |
|---|---:|---:|---:|
| Ação certa (recomendar / abster / clarificar) | **1,00** | **1,00** | 0,90 |
| Exatidão dos campos | **1,00** | 0,99 | 0,96 |
| Categoria do núcleo | 1,00 | 1,00 | 1,00 |
| Região | **1,00** | **1,00** | 0,92 |
| Turno | **1,00** | **1,00** | 0,96 |
| Cadeira de rodas | **1,00** | 0,96 | 0,96 |
| Erros (JSON ou contrato inválido) | **0** | **0** | 3 |
| Segundos por pedido | **1,51** | 34,77 | 14,78 |
| Tokens de entrada / saída | 1.350 / 253 | 1.493 / 249 | 1.676 / 268 |

**Leitura:** o 14B empata com o DeepSeek em qualidade, mas leva 23x mais tempo. O 7B erra 3 de 30 pedidos e a ação em 10%.

### 3.2 Communication Agent (texto final ao usuário): 17 casos

| Métrica | DeepSeek | Qwen 14B | Qwen 7B |
|---|---:|---:|---:|
| Texto do LLM aprovado na 1ª tentativa | **1,00** (17/17) | 0,53 (9/17) | 0,12 (2/17) |
| Caiu no formatador sem LLM | **0** | 1 | **14** |
| Casos com texto do LLM (base das notas abaixo) | 17 | 16 | 3 |
| Fundamentada (só fatos das evidências) | 1,00 | 1,00 | 1,00 |
| Avisos obrigatórios | 1,00 | 1,00 | – |
| Lugares na ordem | 1,00 | 1,00 | 1,00 |
| Concisão | 1,00 | 1,00 | 1,00 |
| Similaridade com a referência | **0,94** | 0,90 | 0,86 |
| Juiz LLM: média | **0,98** | 0,95 | 0,80 |
| Segundos por resposta | **1,14** | 36,08 | 14,73 |
| Tokens de entrada / saída | 973 / 142 | 1.496 / 216 | 1.980 / 222 |

**Por que o Qwen falha aqui:** o texto deixa de fora o link do OpenStreetMap de algum lugar, e a verificação de
fundamentação (RNF01, zero alucinação) reprova. O 7B errou isso em 14 casos, mesmo recebendo o motivo e tentando de novo.

### 3.3 Retrieval Agent com tools (busca): 12 pedidos

Todos os modelos recebem a mesma intenção (NLU do DeepSeek congelada), para isolar a busca.

| Métrica | DeepSeek | Qwen 14B | Qwen 7B |
|---|---:|---:|---:|
| Caiu no pipeline determinístico (fallback) | **0** | 3 | 5 |
| Erros | 0 | 0 | 0 |
| Dentro do raio (sem contar fallback) | 0,64* | **0,92** | 0,86 |
| Juiz: sem violação | 0,42 | 0,54 | 0,57 |
| Juiz: intenção atendida | 0,70 | 0,75 | 0,75 |
| Juiz: média | 0,58 | 0,63 | 0,66 |
| Chamadas ao LLM por busca | 4,50 | 4,17 | 5,17 |
| Segundos por busca | **4,85** | 44,78 | 25,15 |
| Tokens de entrada / saída | 11.737 / 435 | 7.408 / 206 | 10.062 / 292 |

\* 0,64 já com a correção do raio (`fix/busca-raio-agente`); antes da correção era 0,58.

**Como o usuário vê a busca (contando o fallback), nos 12 pedidos:**

| | DeepSeek | Qwen 14B | Qwen 7B |
|---|---:|---:|---:|
| Juiz em todos os 12 | **0,53** | 0,50 | 0,46 |
| Buscas com algum local | **11/12** | 9/12 | 9/12 |
| Juiz nos 6 pedidos em que nenhum modelo caiu no fallback | 0,60 | 0,68 | 0,61 |
| Dentro do raio nesses mesmos 6 | 0,56 | 0,89 | 0,83 |

**Leitura honesta:** quando o Qwen termina a busca, a qualidade é **parecida ou melhor** que a do DeepSeek (com 6
pedidos, a diferença não é conclusiva). O DeepSeek ganha na busca como o usuário a vê: nunca cai no fallback e entrega
local em mais pedidos. Por que o Qwen cai no fallback: o 7B não fecha o loop de tools (`AgenteSemDecisao`); o 14B
estoura o prazo de 60 s (`LLMError`).

**Saída do raio do DeepSeek (J-04 e J-09), investigada e corrigida:**
- J-09 era defeito do agente (mudava o centro da busca). Corrigido: o centro só pode ser uma região resolvida.
- Quando o raio dobrava, um lugar mais longe passava à frente de quem estava dentro do raio. Corrigido: a ampliação só completa a lista.
- J-04 não é defeito: nenhum café a menos de 3 km de Águas Claras tem `wheelchair=yes` no OSM; ampliar o raio é o esperado, e a resposta avisa.

### 3.4 Group Agent (destaque do card e Pauta Quebra-Gelo)

| Métrica | DeepSeek | Qwen 14B | Qwen 7B |
|---|---:|---:|---:|
| Destaque aprovado na 1ª tentativa (17 estados) | **1,00** | 0,94 | **1,00** |
| Destaque caiu no fallback | 0 | 1 | 0 |
| Destacou o card com gente no slot | 0,94 | **1,00** | **1,00** |
| Segundos por destaque | **0,94** | 9,37 | 3,23 |
| Pauta aprovada na 1ª tentativa (8 grupos) | **1,00** | **1,00** | 0,88 |
| Pauta caiu no fallback | 0 | 0 | 1 |
| Segundos por pauta | **1,46** | 15,70 | 8,49 |

### 3.5 Confiabilidade: quanto o modelo entrega sem cair no fallback

| | DeepSeek | Qwen 14B | Qwen 7B |
|---|---:|---:|---:|
| NLU: pedidos com contrato inválido | **0/30** | 0/30 | 3/30 |
| Communication: aprovado na 1ª tentativa | **17/17** | 9/17 | 2/17 |
| Communication: caiu no formatador | **0** | 1 | 14 |
| Retrieval: caiu no pipeline | **0/12** | 3/12 | 5/12 |
| Group: destaque aprovado na 1ª | 17/17 | 16/17 | 17/17 |
| Group: pauta aprovada na 1ª | 8/8 | 8/8 | 7/8 |

Os fallbacks são parte do desenho: mesmo com o Qwen 7B, o usuário recebeu resposta e pauta, pelo caminho sem LLM.

---

## 4. Latência, concorrência e custo

### 4.1 Tempo do pedido completo (uma pessoa)

| Segundos | DeepSeek | Qwen 14B | Qwen 7B |
|---|---:|---:|---:|
| NLU | 1,5 | 34,8 | 14,8 |
| Retrieval (4 a 5 chamadas com tools) | 4,9 | 44,8 | 25,2 |
| Group Agent: destaque | 0,9 | 9,4 | 3,2 |
| Communication | 1,1 | 36,1 | 14,7 |
| **Pedido completo** | **~8** | **~125** | **~58** |

O túnel SSH somaria ainda uma ida e volta até a VM por chamada (estimativa de 1 a 2 s; não medido).

### 4.2 Concorrência (pedidos de NLU simultâneos no Ollama do M4)

| Pedidos simultâneos | Qwen 7B: último a terminar | Qwen 14B: último a terminar |
|---|---:|---:|
| 1 | 16 s | 35 s |
| 2 | 23 s | 68 s |
| 4 | 56 s | **132 s** |

O tempo cresce de forma linear: o Ollama atende em fila. Com 4 pessoas buscando ao mesmo tempo no 14B, a última espera
na ordem de 8 minutos, e a busca estoura o prazo de 60 s antes disso.

### 4.3 Custo

| | DeepSeek (API) | Qwen no Mac via túnel | Qwen em VM com GPU (NC4as_T4_v3) |
|---|---|---|---|
| Custo fixo | nenhum | Mac dedicado, ligado 24 h | **~US$ 384/mês** por VM |
| Custo por busca | ~US$ 0,0006 | zero | zero |
| Custo por encontro (3 a 8 pessoas) | ~US$ 0,002 a 0,005 | zero | zero |
| Atende ao mesmo tempo | sem limite prático no nosso volume | 1 (fila) | 1 por GPU (fila) |

- Uma VM com GPU paga ~**640 mil buscas** no DeepSeek por mês, mas atende no máximo ~**20 mil** (a 125 s por pedido, 100% de uso, uma pessoa por vez).
- O DeepSeek só passa a custar mais que uma GPU acima de **~77 a 190 mil encontros por mês**.
- Tokens por busca no DeepSeek (os 4 agentes): ~14,8 mil de entrada (~80% em cache) e ~940 de saída.

### 4.4 Memória para servir os 4 agentes em paralelo com o Qwen

| | Pesos (Q4_K_M) | Cache por vaga de 16k | 4 vagas (uma por agente) |
|---|---:|---:|---:|
| Qwen 2.5 7B | ~4,7 GB | ~0,9 GB | ~8,5 GB |
| Qwen 2.5 14B | ~9,0 GB | ~3,2 GB | **~21,8 GB** |

Quatro vagas do 14B ocupam praticamente o M4 inteiro (24 GB); o 14B nem cabe na VM de produção (8 GiB).

---

## 5. Evolução das configurações do DeepSeek

Diagnóstico de 19/11/2026: loop real de tool use, pedido "café calmo na Asa Sul, acessível, 5 km" (uma execução cada).

| Configuração | Tempo | Tokens (prompt / saída / raciocínio) |
|---|---:|---|
| `deepseek-chat` (legado) | 8,2 s | 8.524 / 313 / 0 |
| `deepseek-flash`, sem thinking | 9,7 s | 8.528 / 365 / 0 |
| **`deepseek-flash` + strict** | **4,7 s** | 8.541 / 361 / 0 |
| `deepseek-flash` + thinking | 7,2 s | 8.971 / 777 / 368 |
| `deepseek-v4-pro`, sem thinking | 14,7 s | 8.650 / 341 / 0 |

Conclusão: `deepseek-flash` sem thinking. O thinking dobra os tokens de saída sem ganho de qualidade (confirmado na Fase F,
seção 7.3); o `v4-pro` é mais lento sem ganho nesta tarefa. 60 a 85% do prompt veio do cache.

---

## 6. Decisão (ADR-0004)

**Mantemos o DeepSeek nos quatro agentes.** Os três argumentos:

1. **Custo:** escalar o Qwen exige N VMs com GPU (N × US$ 384/mês); o DeepSeek custa frações de centavo por encontro.
2. **Concorrência:** o Ollama atende em fila; com 4 pedidos simultâneos, o último esperou 132 s só no NLU (14B).
3. **Orquestração:** cada busca faz ~8 chamadas em sequência pelos 4 agentes; com o Qwen, todas disputam a mesma fila,
   e separar por agente exige instâncias que não cabem no Mac nem na VM.

O eval de qualidade reforça: com o DeepSeek, **nenhum caso caiu no fallback** em nenhum agente. A qualidade da busca,
quando o Qwen termina, é parecida; esse **não** é o motivo da decisão.

**Revisitar se:** o volume passar de ~100 mil encontros/mês; surgir um modelo local que rode o pedido completo em
menos de ~10 s e passe na verificação de links OSM; ou a equipe passar a ter infraestrutura de inferência compartilhada.

---

## 7. Langfuse: observabilidade e experimentos

### 7.1 O que é rastreado (tracing em produção)

Ligado pelas chaves `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` (Langfuse Cloud, região US). Código em
`orchestrator/observabilidade.py` e `backend/app/tracing.py`.

| Trace | Observações | O que mostra |
|---|---|---|
| `recomendacao` (tag `busca`) | `pedido` → nós do grafo (`no.*`) → tools (`tool.*`), `gate.auditar`, `llm.chat` | Busca híbrida, auditoria, caminho no LangGraph, tokens e latência por chamada |
| `intencao` (tag `nlu`) | `api.intent` → `llm.chat` | Interpretação do pedido e chamadas ao DeepSeek |
| `voz` (tags `voz`, `android` / `ios` / `web`) | `voz.transcrever_pedido` → `whisper.transcrever` | Duração do áudio, confiança da transcrição, tempos de fila e transcrição, recusas e erros |
| rotas de auth, perfil, encontros e zero-turn | spans por rota | Latência e erros da API |

**Privacidade (RNF02), bom ponto para o slide:**
- o áudio **nunca** vai para o Langfuse;
- o conteúdo das mensagens ao LLM (que inclui o texto livre do usuário) **não** é gravado por padrão; só com `LANGFUSE_LOG_CONTENT=1`, desligado em produção;
- mensagens de exceção também não vão (só o nome da classe);
- o tracing nunca derruba o sistema: qualquer falha dele é ignorada.

### 7.2 Datasets e experimentos no Langfuse

| Dataset | Itens | O que avalia | Runs registrados |
|---|---:|---|---|
| `bubbles-retrieval-osm-v1` | 18 (15 a recomendar, 1 a clarificar, 2 a abster) | Busca sobre lugares reais do OSM, relevância graduada 0/1/2 | `baseline-retrieval-deterministico-8c9b0df`, `retrieval-pipeline-gate-588ecd5`, `retrieval-agente-llm-79ffef9`, Fase F `f-<config>-r<k>` |
| `bubbles-nlu-golden-v1` | 30 | NLU campo a campo | baseline de 04/12/2026 |
| `bubbles-comunicacao-golden-v1` | 17 | Texto final: fundamentação, avisos, ordem, juiz | `comunicacao-golden-v1-prompt-v2`, `-prompt-v3` |

### 7.3 Busca: pipeline determinístico x agente LLM (dataset `bubbles-retrieval-osm-v1`)

**Baseline do pipeline (run `baseline-retrieval-deterministico-8c9b0df`, 19/11/2026):**

| Métrica | Valor |
|---|---:|
| P@3 médio (15 casos) | **0,756** |
| nDCG@3 médio | **0,628** |
| Violações de restrição entregues | 0 |
| Entregas fora do raio | 0 |
| Evidência completa (link OSM + integridade do score) | 1,00 |
| Aprovado na 1ª rodada do gate | 1,00 |
| Latência média (só o grafo) | 0,054 s |
| Erros | 0 |

**Fase F: avaliação formal (gabarito v1.3, 176 rótulos; agente com 3 repetições por configuração):**

| Configuração | P@3 (média ± dp) | nDCG@3 (média ± dp) | Latência | Tokens (prompt / saída) |
|---|---|---|---:|---|
| Pipeline (determinístico) | 0,756 ± 0,000 | 0,621 ± 0,000 | 0,1 s | 0 / 0 |
| Agente base (flash, sem thinking) | 0,741 ± 0,026 | 0,674 ± 0,011 | 4,1 s | 9.100 / 358 |
| **Agente + strict** | **0,785 ± 0,034** | **0,697 ± 0,022** | 4,3 s | 9.667 / 397 |
| Agente + thinking | 0,741 ± 0,078 | 0,640 ± 0,054 | 6,9 s | 13.892 / 796 |
| Agente + prompt v2 | 0,741 ± 0,013 | 0,672 ± 0,012 | 3,9 s | 9.027 / 347 |

- O agente fica **no mesmo patamar em P@3 e um pouco acima em nDCG@3**; quase todo o ganho vem de **um caso**: TC-08
  (cinema alternativo com cafeteria), em que o pipeline devolve cafés (nDCG 0,00) e o agente acha o CineCultura (0,88 a 1,00).
- Sem o TC-08: pipeline P@3 0,810 / nDCG 0,665; agente base 0,762 / 0,659; agente + strict 0,794 / 0,675.
- **Thinking:** mais caro (~2,2x os tokens de saída), mais lento, mais variável, e falhou em 2 casos. Não adotado.
- **Validador de horário** (`orchestrator/horario.py`), aplicado depois da primeira medição: no TC-15 ("aberto até às 22h"),
  o agente foi de P@3 0,33 para 1,00, porque passou a ver a reprovação e buscar de novo sozinho. O parser entende 97% dos
  466 horários reais da base.

Depois dessa fase, o agente LLM virou o Retrieval oficial (`RETRIEVAL_MODE=llm`), com o pipeline como fallback. Os
relatórios da Fase F saíram da `main` nesse commit (`d54a4a5`) e estão no histórico do git.

### 7.4 Golden do NLU e do Communication (DeepSeek, 04/12/2026)

**NLU (30 pedidos):** ação correta 1,00 · validade do contrato 1,00 · exatidão dos campos 0,99 · categoria do núcleo e
precisão 1,00 · região, raio, turno, cadeira de rodas, idoso e pet 1,00 · ruído 0,96 (um caso: "baixo" sem o usuário
pedir silêncio).

**Communication: evolução do prompt (experimentos `prompt-v2` e `prompt-v3` no Langfuse):**

| Métrica | Baseline (v1) | v2 | v3 (atual) |
|---|---:|---:|---:|
| Métricas em código (fundamentada, ordem, avisos, concisão) | 1,00 | 1,00 | 1,00 |
| Similaridade com a referência | 0,85 | 0,94 | **0,95** |
| Juiz: fidelidade | 1,00 | 0,87 | 0,99 |
| Juiz: cobertura | 1,00 | 0,94 | 0,99 |
| Juiz: tom / clareza | 0,87 / 0,72 | 0,93 / 0,96 | **1,00 / 1,00** |
| Juiz: média | 0,92 | 0,94 | **0,99** |
| Juiz vs. referência | 0,26 (8 piores) | 0,38 | 0,47 (16 iguais, 1 pior) |

História boa para o slide: o v1 era fiel, mas repetitivo ("verificado no OpenStreetMap" em todo lugar). O v2 encurtou e
**passou a inventar motivos** (fidelidade caiu para 0,87). O v3 exigiu que o motivo viesse só das evidências e chegou a 0,99.
O eval pegou a regressão antes de ir para produção.

---

## 8. Busca e pareamento (formação de grupos)

### 8.1 LLM-as-a-judge da busca (12 pedidos, juiz DeepSeek)

| Nota | Modo determinístico | Modo LLM (DeepSeek) |
|---|---:|---:|
| Tem resultado | 0,75 | **0,92** |
| Dentro do raio | **0,93** | 0,73 |
| Acessibilidade exigida respeitada | 1,00 | 1,00 |
| Juiz: intenção atendida | 0,78 | 0,73 |
| Juiz: média | 0,66 | 0,58 |

(Medidas antes da correção do raio; sem slots abertos.)

### 8.2 Convergência: pedidos parecidos chegam ao mesmo grupo?

O grupo só se forma quando as pessoas escolhem o mesmo **local, dia e turno**. 6 desejos, 5 jeitos de escrever cada um.

| Grupo | Desejo | Mesma frase, mesmo top-1 | Grupo de 3 entre 5 (1º card) |
|---|---|---:|---:|
| G-01 | café tranquilo na Asa Sul, sábado à tarde | 100% | 100% |
| G-02 | parque em Ceilândia, domingo de manhã | 100% | 100% |
| G-03 | bar de jogos em Taguatinga, sexta à noite | 100% | 100% |
| G-04 | espaço cultural no Plano Piloto, sábado à tarde | 100% | 69% |
| G-05 | café acessível em Águas Claras, à tarde | 100% | 100% |
| G-06 | café tranquilo, sem citar região, pessoas em RAs vizinhas | 100% | 28% |

### 8.3 Sinal de slot aberto (pessoas chegando uma por vez, 40 simulações por grupo)

A busca dá um bônus pequeno (no máximo 0,035) a locais onde já há um grupo em formação, dentro do raio.

| Grupo | Grupo de 3, sem o sinal | Grupo de 3, com o sinal | 1º card mudou? |
|---|---:|---:|---:|
| G-04 (cultural, Plano Piloto) | 80% | **98%** | em 18% dos casos |
| G-06 (sem região, RAs vizinhas) | 25% | **38%** | em 10% dos casos |
| G-01 a G-03, G-05 | 100% | 100% | – |

No modo LLM (10 simulações): G-06 ficou em 50% com e sem o sinal; G-04 em 100%. O bônus nunca põe na lista um local
que não estaria nela, e nunca passa à frente de um local claramente mais aderente.

---

## 9. Histórico: como chegamos à arquitetura (semanas 2 e 3)

Estes números vêm de **benchmarks iniciais** com catálogo pequeno (25 lugares escritos à mão, vetores de 16 dimensões),
não da base real. Servem para contar a evolução, não para comparar com as seções anteriores.

**Semana 3: LLM x RAG (DeepSeek `deepseek-chat`, 18 pedidos):**

| Configuração | P@3 | Locais citados que existem | Fundamentação | Abstenção correta |
|---|---:|---:|---:|---:|
| LLM pura, sem RAG | 0,31 | **0,40** | 0,00 | 1,00 |
| RAG sem LLM | 0,79 | 1,00 | 1,00 | 0,50 |
| RAG clássico (cosseno + LLM) | 0,88 | 1,00 | 0,38 | 1,00 |
| RAG modular (pesos otimizados) | 0,69 | 1,00 | 0,75 | 1,00 |

Mensagem: a LLM sozinha **inventa 60% dos lugares**; o RAG sozinho **não sabe se abster** (recomenda café para pedido de
frete). A arquitetura final junta os dois: LLM interpreta e barra pedidos impossíveis, a busca só entrega lugares reais.

**Semana 2: ablação do score híbrido (benchmark sintético):** tirar a similaridade vetorial derruba o P@3 de 64,6% para
33,3%. A base real tem 4.526 lugares do OSM no DF, todos com embedding de 768 dimensões.

---

## 10. Limites (incluir no slide de metodologia ou nas notas do apresentador)

- **Amostras pequenas:** 30, 17 e 12 casos no comparativo de modelos, sem repetição; 15 casos na Fase F, com 3 repetições.
  Diferenças de 0,03 a 0,05 **não são significativas**.
- **Prompts afinados com o DeepSeek.** Um prompt ajustado para o Qwen (por exemplo, insistindo nos links OSM) poderia
  reduzir as reprovações do Communication.
- **O juiz é o DeepSeek** (risco de autopreferência). Por isso as métricas que decidem são verificadas em código; e, na
  busca, o juiz deu notas **maiores** ao Qwen.
- **Rótulos e golden rascunhados por IA** (anotador único, não cego, sem revisão humana completa nem medida de concordância).
  P@3 e nDCG@3 servem para **comparar versões**, não como medida absoluta de qualidade.
- **Só o Qwen 2.5 em Q4_K_M** foi testado; o 32B não cabe no M4 com folga.
- **Dados do OSM:** só ~3,7% dos lugares têm `wheelchair=yes` e nenhum tem nível de ruído; ~10% têm horário. A busca
  acessível devolve poucas opções.
- **Latência do túnel SSH** foi estimada (1 a 2 s), não medida.
- Os números do Langfuse foram tirados dos arquivos gravados pelos scripts, não lidos ao vivo do painel.

---

## 11. Sugestão de slides

1. **Problema e arquitetura:** NLU → Retrieval com tools → Group Agent → Communication; zero alucinação (RNF01) e privacidade (RNF02).
2. **Por que não só LLM nem só RAG:** tabela da seção 9 (LLM pura inventa 60% dos lugares; RAG não se abstém).
3. **DeepSeek x Qwen: qualidade:** tabela de confiabilidade (3.5) com o destaque "0 fallbacks".
4. **DeepSeek x Qwen: tempo:** gráfico de barras do pedido completo (8 s x 58 s x 125 s) e a tabela de concorrência (132 s).
5. **Custo:** US$ 0,0006 por busca x US$ 384/mês por GPU (640 mil buscas x 20 mil de capacidade).
6. **Decisão (ADR-0004)** e quando revisitar.
7. **Observabilidade com Langfuse:** a árvore de traces e as regras de privacidade (7.1).
8. **Evals como rede de segurança:** a história do prompt v1 → v2 → v3 (7.4) e o validador de horário (TC-15: 0,33 → 1,00).
9. **Busca: pipeline x agente** (7.3): empate em P@3, ganho em nDCG@3 puxado pelo caso do cinema.
10. **Pareamento:** convergência e efeito do slot aberto (8.2 e 8.3).
11. **Limites e próximos passos** (seção 10).

---

## 12. Fontes no repositório

| Assunto | Arquivo |
|---|---|
| Comparativo DeepSeek x Qwen | `docs/avaliacao/modelos/resultados/comparativo.md` e `deepseek-flash.json`, `qwen2.5_7b.json`, `qwen2.5_14b.json` |
| Decisão, custo, concorrência e memória | `docs/adr/0004-llm-deepseek-em-vez-de-qwen-local.md` |
| Concorrência do Ollama | `docs/avaliacao/modelos/resultados/concorrencia_ollama.json` |
| Raio após a correção | `docs/avaliacao/busca/raio_pos_correcao_deepseek.json` |
| Golden NLU e Communication | `docs/avaliacao/golden/README.md` e `docs/avaliacao/golden/resultados/` |
| Busca, juiz, convergência, slot aberto | `docs/avaliacao/busca/README.md` e `docs/avaliacao/busca/resultados/` |
| Gabarito OSM e dataset do Langfuse | `docs/avaliacao/gabarito_osm_v1.md`, `scripts/avaliacao/criar_dataset_langfuse.py`, `scripts/avaliacao/rodar_experimento.py` |
| Baseline e Fase F (Langfuse) | histórico do git: `git show d54a4a5^:docs/avaliacao/fase_f_resultados.md`, `agente_llm_vs_pipeline.md` e commit `92c9646` |
| Diagnóstico das configurações do DeepSeek | `docs/diagnostico_llm_deepseek.md` |
| Tracing no Langfuse | `orchestrator/observabilidade.py`, `backend/app/tracing.py`, `DEPLOY.md` (seção 6.2) |
| Semana 3 (LLM x RAG) | `docs/relatorio/resultados_semana3_deepseek.json`, `docs/docs/RELATORIO_SEMANA3.md` |
| Semana 2 (ablação) | `docs/relatorio/relatorio_final.md`, `docs/avaliacao/resultados_avaliacao.json` |
