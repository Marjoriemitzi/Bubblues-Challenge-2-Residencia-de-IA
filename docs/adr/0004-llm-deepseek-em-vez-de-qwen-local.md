---
status: accepted
---

# LLM dos agentes: DeepSeek (API) em vez de Qwen 2.5 local via túnel SSH

Os quatro agentes com LLM do Bubbles (NLU, Retrieval com tools, Group Agent e Communication) usam o **DeepSeek**
(`deepseek-flash`, API, thinking desligado). A alternativa avaliada foi rodar o **Qwen 2.5** num Mac da equipe e
expor o Ollama para a VM de produção (Azure **B2as_v2**, North Central US: 2 vCPU, 8 GiB, sem GPU) por **túnel SSH
reverso**, como em outro projeto da equipe. Mantemos o DeepSeek.

## Resumo

Os argumentos principais são três:

1. **Custo.** O Qwen local tem custo zero de API, mas não escala de graça. Para atender mais de uma pessoa por vez é
   preciso mais máquinas com GPU. Uma única VM com GPU custa o mesmo que ~640 mil buscas no DeepSeek por mês e
   atende, no máximo, ~20 mil.
2. **Concorrência.** Um Ollama atende os pedidos praticamente em fila. Com 4 pedidos de NLU ao mesmo tempo, o último
   esperou 132 s (Qwen 14B). O pedido completo de um único usuário já leva ~125 s, contra ~8 s no DeepSeek.
3. **Orquestração dos agentes.** Cada busca faz ~8 chamadas em sequência, espalhadas pelos 4 agentes, e todas
   disputariam a mesma fila. Separar por agente exige várias instâncias do Qwen alocadas ao mesmo tempo, e elas não
   cabem nem no Mac de 24 GB nem na VM de 8 GiB. Com o DeepSeek, a concorrência e o cache são problema do provedor.

O eval de qualidade (abaixo) reforça a decisão. Com o DeepSeek, nenhum caso caiu no fallback em nenhum dos quatro
agentes. O Qwen 7B cai no formatador em 14 de 17 respostas, e o 14B estoura o prazo da busca. A qualidade da busca,
quando o Qwen termina, é parecida.

Números: [`docs/avaliacao/modelos/resultados/comparativo.md`](../avaliacao/modelos/resultados/comparativo.md),
gerados por `scripts/avaliacao/comparar_modelos.py`. A concorrência está em `concorrencia_ollama.json`, na mesma pasta.

## Argumento 1: custo

| | DeepSeek (API) | Qwen no Mac via túnel | Qwen em VM com GPU (NC4as_T4_v3, T4 16 GB) |
|---|---|---|---|
| Custo fixo | nenhum | o Mac fica dedicado, ligado 24 h | **~US$ 384/mês** por VM (US$ 0,526/h on demand, North Central US) |
| Custo por busca | ~US$ 0,0006 (~14,8 mil tokens de entrada, ~80% em cache, e ~940 de saída) | zero | zero |
| Custo por encontro (3 a 8 pessoas) | ~US$ 0,002 a 0,005 | zero | zero |
| Atende ao mesmo tempo | sem limite prático para o nosso volume | 1 (fila) | 1 por GPU (fila) |

O custo fixo de **uma** VM com GPU paga ~640 mil buscas no DeepSeek por mês (384 ÷ 0,0006). Com o Qwen 14B a ~125 s
por pedido, essa mesma VM atende no máximo ~20 mil buscas por mês: 30 dias × 86.400 s ÷ 125 s, com uso de 100%, uma
pessoa por vez. Para ter concorrência real seriam N VMs (N × US$ 384). O DeepSeek só passa a custar mais que uma GPU
acima de ~77 a 190 mil encontros por mês, e nesse volume uma GPU já não daria conta.

A própria B2as_v2 não serve de alternativa barata. O 14B (~9 GB de pesos) não cabe nos 8 GiB, e o 7B dividiria 2 vCPU
sem GPU com o Postgres, a API e o modelo de embeddings.

## Argumento 2: concorrência

Pedidos de NLU simultâneos no Ollama do M4 (`concorrencia_ollama.json`):

| Pedidos simultâneos | Qwen 7B: último a terminar | Qwen 14B: último a terminar |
|---|---:|---:|
| 1 | 16 s | 35 s |
| 2 | 23 s | 68 s |
| 4 | 56 s | **132 s** |

O tempo cresce de forma linear: o Ollama enfileira. Isso foi só o NLU. O pedido completo (NLU, busca, grupo e
comunicação) leva, para **uma** pessoa:

| Segundos | DeepSeek | Qwen 14B | Qwen 7B |
|---|---:|---:|---:|
| NLU | 1,5 | 34,8 | 14,8 |
| Retrieval (4 a 5 chamadas com tools) | 4,9 | 44,8 | 25,2 |
| Group Agent: destaque | 0,9 | 9,4 | 3,2 |
| Communication | 1,1 | 36,1 | 14,7 |
| **Pedido completo** | **~8** | **~125** | **~58** |

O túnel ainda soma uma ida e volta até North Central US por chamada. É uma estimativa de 1 a 2 s por pedido; não foi
medido, porque o túnel não foi montado para este eval.

Com 4 pessoas buscando ao mesmo tempo no 14B, a última espera da ordem de 8 minutos. Antes disso, o Retrieval estoura
o prazo de 60 s que tem em produção e cai no pipeline sem LLM, como já aconteceu em 3 de 12 buscas **sem nenhuma
concorrência**.

## Argumento 3: orquestração dos agentes e vários Qwen alocados

Uma busca não é uma chamada ao LLM. É uma sequência orquestrada:

```
NLU (1) -> Retrieval com tools (4 a 5, em loop, com prazo de 60 s) -> Group Agent (1) -> Communication (1)
                                                                  + Pauta Quebra-Gelo (1 por grupo, 30 min antes)
```

Com o Qwen local, há duas formas de servir isso, e as duas são ruins:

- **Uma instância para todos os agentes.** Todas as chamadas de todos os usuários entram na mesma fila. Uma
  pessoa no meio do loop do Retrieval espera atrás do Communication de outra e estoura o prazo. Não dá para priorizar
  o agente mais crítico sem escrever um roteador próprio.
- **Instâncias separadas (por agente ou para paralelismo).** Cada instância, ou cada vaga paralela
  (`OLLAMA_NUM_PARALLEL`), reserva memória para o próprio cache de contexto. Com 16 mil tokens de contexto, em fp16:

  | | Pesos (Q4_K_M) | Cache por vaga de 16k | 4 vagas (uma por agente) |
  |---|---:|---:|---:|
  | Qwen 2.5 7B | ~4,7 GB | ~0,9 GB | ~8,5 GB |
  | Qwen 2.5 14B | ~9,0 GB | ~3,2 GB | **~21,8 GB** |

  O cache foi calculado pela arquitetura: camadas × cabeças KV × dimensão × 2 × 2 bytes por token. São 48 camadas e 8
  cabeças no 14B, e 28 camadas e 4 cabeças no 7B. Quatro vagas do 14B ocupam praticamente o M4 inteiro, com 24 GB, e
  ainda assim os pedidos dividem a mesma GPU, então cada um fica mais lento. Duas instâncias do 14B em processos
  separados nem cabem.

Além disso, a equipe passaria a operar coisas que hoje não existem:
- o túnel SSH, que precisa reconectar sozinho;
- o Mac acordado e na rede, que vira um ponto único de falha para os 4 agentes;
- o modelo carregado: o Ollama descarrega modelos sob pressão de memória, e recarregar o 14B leva segundos;
- a versão do modelo e a configuração de contexto em cada máquina;
- o monitoramento disso tudo.

Com o DeepSeek, os agentes fazem chamadas HTTP independentes. A concorrência, o escalonamento e o cache de prompt
(~80% da entrada) são do provedor, e a orquestração do LangGraph fica igual com 1 ou com 100 usuários.

## Evidência de apoio: qualidade e confiabilidade

### Como foi medido

| | |
|---|---|
| Modelos | `deepseek-flash` (API) · `qwen2.5:7b` e `qwen2.5:14b` (Ollama 0.32, Q4_K_M, **num_ctx 16384**) |
| Máquina do Qwen | Apple M4, 24 GB (GPU Metal). É a máquina que serviria o túnel. |
| NLU | golden de 30 pedidos (`docs/avaliacao/golden/nlu_golden_v1.json`), comparado campo a campo, em código |
| Communication | golden de 17 casos com evidências congeladas. Avaliação em código (fundamentação RNF01, avisos, ordem, concisão), similaridade com a referência e juiz LLM. |
| Retrieval (tools) | 12 pedidos do juiz (`docs/avaliacao/busca/casos_juiz_v1.json`), todos com a **mesma intenção** (NLU DeepSeek congelada), para isolar a busca |
| Group Agent | destaque em 17 estados, com 2 pessoas plantadas no slot do 2º card, e Pauta Quebra-Gelo em 8 grupos sintéticos |
| Juiz | sempre o DeepSeek, para todos os modelos. As métricas principais são verificadas em código e não usam juiz. |

O `num_ctx 16384` importa. Com a janela de contexto padrão, o Ollama corta o prompt em silêncio (o do Retrieval
passa de 8 mil tokens), e o Qwen perderia por um defeito de configuração, não por ser pior.

### Confiabilidade: quanto do trabalho o modelo consegue entregar sem cair no fallback

Cada agente tem um fallback sem LLM: o extrator, o pipeline, o formatador ou a regra fixa. Quando o modelo falha, o
usuário ainda recebe uma resposta, mas ela não veio do modelo.

| | DeepSeek | Qwen 14B | Qwen 7B |
|---|---:|---:|---:|
| NLU: pedidos que falharam (contrato inválido) | 0/30 | 0/30 | **3/30** |
| NLU: ação certa (recomendar, abster ou clarificar) | 1,00 | 1,00 | 0,90 |
| NLU: exatidão dos campos | 1,00 | 0,99 | 0,96 |
| Communication: texto aprovado na 1ª tentativa | **17/17** | 9/17 | 2/17 |
| Communication: caiu no formatador | 0 | 1 | **14** |
| Retrieval: caiu no pipeline determinístico | **0/12** | 3/12 | 5/12 |
| Group Agent: destaque aprovado na 1ª tentativa | 17/17 | 16/17 | 17/17 |
| Group Agent: pauta aprovada na 1ª tentativa | 8/8 | 8/8 | 7/8 |

Por que o Qwen falha:

- **Communication:** o texto não traz o link do OpenStreetMap de algum lugar, e a verificação de fundamentação (RNF01)
  reprova. O 7B errou isso em 14 casos, mesmo depois de receber o motivo e tentar de novo.
- **Retrieval 7B:** o modelo não fecha o loop de tools (`AgenteSemDecisao`).
- **Retrieval 14B:** estoura o prazo de 60 s que o agente tem em produção (`LLMError`).

### Qualidade, quando o modelo entrega

| | DeepSeek | Qwen 14B | Qwen 7B |
|---|---:|---:|---:|
| Communication: juiz (média) | 0,98 | 0,95 | 0,80 (só 3 casos) |
| Communication: similaridade com a referência | 0,94 | 0,90 | 0,86 |
| Retrieval: juiz, nos 6 pedidos em que **nenhum** modelo caiu no fallback | 0,60 | 0,68 | 0,61 |
| Retrieval: dentro do raio, nos mesmos 6 pedidos | 0,56 | 0,89 | 0,83 |
| Retrieval: juiz em todos os 12, contando o que o usuário vê (com o fallback) | **0,53** | 0,50 | 0,46 |
| Retrieval: buscas com algum local, nos 12 | **11/12** | 9/12 | 9/12 |

Na busca, **a tese não se confirma em qualidade**. Nos 6 pedidos pareados, o Qwen 14B ficou igual ou melhor, e o
DeepSeek devolveu lugares fora do raio do perfil (5 a 6 km com raio de 3 km, em J-04 e J-09). Com só 6 pedidos, a
diferença não é conclusiva. Parte disso era um defeito, já corrigido, e parte é ampliação legítima do raio. Os
detalhes estão em "Consequências".

O DeepSeek ganha na busca **como o usuário a vê**: ele nunca cai no fallback e entrega local em mais pedidos.

## Decisão

Mantemos o **DeepSeek** nos quatro agentes.

Os argumentos que decidem são o custo, a concorrência e a orquestração. Servir quatro agentes encadeados para várias
pessoas ao mesmo tempo exigiria várias instâncias do Qwen com GPU, a ~US$ 384/mês cada. O DeepSeek atende o mesmo
volume por frações de centavo por encontro, sem fila e sem infraestrutura própria.

O eval mostra que a troca também custaria confiabilidade:
- o Qwen cai nos fallbacks com frequência (o Communication no 7B, e a busca nos dois tamanhos);
- o 14B não cabe no prazo da busca nem com uma pessoa só.

A qualidade da busca, quando o Qwen termina, é parecida. Esse não é o motivo da decisão.

## Consequências e pendências

- **Saída do raio na busca com DeepSeek (J-04 e J-09): investigada e corrigida.** Eram três situações diferentes:
  - **J-09, defeito do agente.** Depois de resolver Samambaia, o agente fez uma 2ª busca com o centro ~8 km a leste.
    A `distancia_km` (1,2 km) era medida desse centro novo, e os lugares ficavam a ~5 km de Samambaia. Agora
    `buscar_lugares` recusa um centro que não seja uma região devolvida por `resolver_regiao` (com folga de 1 km). Sem
    região resolvida, as buscas seguintes ficam no centro da primeira.
  - **Defeito da busca, no pipeline também.** Quando o raio dobrava por falta de resultado, os lugares eram
    reordenados só pelo score, e um lugar mais longe com texto mais parecido tirava do top quem estava dentro do raio.
    Agora a ampliação só completa a lista: quem está dentro do raio pedido vem sempre primeiro.
  - **J-04, sem defeito.** Há 10 cafés a menos de 3 km de Águas Claras, mas nenhum tem `wheelchair=yes` no OSM, e o
    pedido exige cadeira de rodas. Ampliar o raio é o comportamento esperado: a busca marca `raio_ampliado` e a
    resposta avisa o usuário. O Qwen 14B ficou "dentro do raio" porque escolheu outro centro (a ADE Águas Claras,
    3,3 km ao sul).

  Depois da correção, "dentro do raio" do DeepSeek nos 12 pedidos foi de 0,58 para 0,64, e o J-09 passou de 0 para 1.
  O juiz ficou igual (0,53). O que sobra fora do raio são ampliações legítimas, sinalizadas ao usuário. Os dados estão
  em `docs/avaliacao/busca/raio_pos_correcao_deepseek.json`. As tabelas acima são do eval original, anterior à
  correção.
- **Os fallbacks continuam obrigatórios.** São eles que permitem trocar de modelo, ou perder o LLM, sem quebrar o
  app. O eval mostra que o desenho funciona: mesmo com o Qwen 7B, as respostas e as pautas saíram, pelo fallback
  quando o modelo falhou.
- **Revisitar se:**
  - o volume passar de ~100 mil encontros por mês, quando o custo de API se aproxima do custo de uma GPU dedicada;
  - surgir um modelo local que rode o pedido completo em menos de ~10 s e passe na verificação do Communication
    (links OSM);
  - a equipe passar a ter uma infraestrutura de inferência compartilhada, e não um Mac com túnel.

  Para repetir o eval:

  ```bash
  python scripts/avaliacao/comparar_modelos.py --modelos deepseek-flash,qwen2.5:7b,qwen2.5:14b
  ```

## Limites do eval

- **Amostras pequenas:** 30, 17 e 12 casos, sem repetição. Diferenças de 0,05 não são significativas.
- **Prompts afinados com o DeepSeek:** os prompts foram escritos e ajustados com o DeepSeek. Um prompt ajustado para o
  Qwen (por exemplo, insistindo nos links OSM) poderia reduzir as reprovações do Communication.
- **Juiz é o DeepSeek:** pode haver viés de autopreferência. Por isso as métricas principais (fallback, fundamentação,
  raio e contrato) são verificadas em código, e, na busca, o juiz deu notas *maiores* ao Qwen.
- **Variantes testadas:** só o Qwen 2.5 quantizado em Q4_K_M. Variantes maiores (32B) não cabem no M4 de 24 GB com
  folga.

## Fontes

- Preço da Standard_NC4as_T4_v3 (Linux, on demand, North Central US, ~US$ 0,526/h):
  [cloudoptimo](https://costcalc.cloudoptimo.com/azure-pricing-calculator/vm/Standard-NC4as-T4-v3),
  [azurespeed](https://www.azurespeed.com/AzureVmPricing/Standard_NC4as_T4_v3) e
  [sparecores](https://sparecores.com/server/azure/Standard_NC4as_T4_v3), consultados em 10/12/2026.
- Custo do DeepSeek por busca: tokens medidos pelo `LLMClient` no app (14,8 mil de entrada, ~80% em cache, e ~940 de
  saída por busca, com os 4 agentes) e preço oficial do V4-Flash.
- Concorrência: `scripts/avaliacao/concorrencia_ollama.py`, com resultado em
  `docs/avaliacao/modelos/resultados/concorrencia_ollama.json`.
