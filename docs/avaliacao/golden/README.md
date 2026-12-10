# Golden dataset e evals das respostas da LLM (v1)

Avalia as duas saídas do Bubbles escritas pela LLM (DeepSeek), cada uma contra um gabarito:

| Agente | O que a LLM produz | Golden | Casos |
|---|---|---|---:|
| NLU | `structured_request` (o pedido interpretado) | `nlu_golden_v1.json`: o esperado campo a campo | 30 |
| Communication | o texto final lido/ouvido pelo usuário | `comunicacao_golden_v1.json`: fatos congelados + resposta de referência | 17 |

O Retrieval continua com o eval próprio (`scripts/avaliacao/rodar_experimento.py`, dataset `bubbles-retrieval-osm-v1`).

## Como o golden foi montado

**NLU.** Os 18 pedidos de `pedidos_teste.json` e mais 12 casos-limite (TC-19 a TC-30) escritos para testar as regras do
prompt: referência relativa ("perto do metrô", "perto da UnB") não é região, raio explícito no texto, madrugada não é
impossível, cadeira de rodas, idoso, pet, som moderado, esclarecimento, fora de escopo e critério impossível.
No `esperado`, campo ausente não é cobrado; listas são os valores aceitos (`null` = nulo). Ex.: "almoço" aceita
`tarde` ou nulo. O raio esperado é 3,0 km quando o texto não cita distância, porque é o padrão do prompt.

**Communication.** Para isolar a LLM, a entrada de cada caso fica congelada. `eval_llm.py congelar` roda o Retrieval
determinístico com o `structured_request` revisado (`structured_requests_final.json`) sobre o catálogo real
(4.537 lugares) e grava as evidências auditadas. Toda execução do eval recebe exatamente os mesmos fatos.
- 15 casos reais (TC-01 a TC-15). 9 trazem o aviso de horário.
- 2 variantes sintéticas (TC-02R e TC-08R) com o raio ampliado, para exercitar o aviso de raio. Na base real, a
  ampliação quase nunca termina com lugares aprovados, então não havia caso real com esse aviso.
- Tons: `helena` (TC-01, TC-09), `carla` (TC-02, TC-02R) e `neutro` (os demais), conforme a persona do pedido.

As referências seguem as regras do prompt do Communication: só os fatos, todos os lugares na ordem com distância e
link, avisos obrigatórios, tom do perfil, sem saudação e até ~150 palavras. Um teste
(`orchestrator/tests/test_evals.py`) garante que toda referência passa nos avaliadores em código.

## Métricas

**NLU** (em código, comparação exata): `nlu_acao_correta` (recomendar/clarificar/abster), `nlu_categoria_nucleo`
(previu ao menos uma categoria do núcleo), `nlu_categorias_precisao` (fração das previstas que estão nas aceitas),
um score por campo (`nlu_regiao`, `nlu_raio_km`, `nlu_ruido`, `nlu_turno`, `nlu_cadeira_rodas`, `nlu_idoso`,
`nlu_pet`) e `nlu_exatidao_campos` (média dos campos cobrados no caso).

**Communication**
- Em código: `com_fundamentada` (mesma verificação do agente: lugares, links e distâncias batem com as evidências e os
  avisos estão no texto), `com_lugares_na_ordem`, `com_avisos`, `com_concisao` (até 150 palavras, sem links),
  `com_abertura_direta` (sem saudação/introdução) e `com_usou_llm` (0 = caiu no formatador determinístico).
- Similaridade: `com_similaridade_referencia`, o cosseno dos embeddings (o mesmo modelo da busca) entre a resposta e a referência.
- Juiz LLM (DeepSeek, temperatura 0, rubrica fechada de 1 a 5, normalizada para 0–1): `juiz_fidelidade`,
  `juiz_cobertura`, `juiz_avisos`, `juiz_tom`, `juiz_clareza`, `juiz_media`, e `juiz_vs_referencia` (pior 0 / igual 0,5 / melhor 1).

## Baseline (04/12/2026, `deepseek-flash`, commit `1e36648`)

| NLU | média |
|---|---:|
| ação correta | 1,00 |
| exatidão dos campos | 0,99 |
| categoria do núcleo / precisão | 1,00 / 1,00 |
| ruído | 0,96 (TC-14: "baixo" sem o usuário pedir silêncio) |

| Communication | média |
|---|---:|
| fundamentada, na ordem, avisos, concisão, abertura direta, usou LLM | 1,00 |
| similaridade com a referência | 0,85 |
| juiz: fidelidade / cobertura / avisos | 1,00 / 1,00 / 1,00 |
| juiz: tom / clareza | 0,87 / 0,72 |
| juiz: média | 0,92 |
| juiz vs. referência | 0,26 (8 piores, 9 iguais, 0 melhores) |

**Leitura.** A resposta era fiel aos fatos em todos os casos; o ponto fraco era a forma. O modelo repetia em cada lugar
"verificado e público no OpenStreetMap", "acessibilidade não especificada" e "ruído não informado", o que alongava o
texto e pesava na leitura em voz alta, principalmente para o perfil `helena` (TC-01: tom 0,50). O NLU está perto do
teto neste golden: casos mais difíceis (gírias, erros de transcrição de voz, pedidos com duas intenções) são o próximo passo.

## Ajuste do prompt do Communication (04/12/2026)

Mudanças em `orchestrator/communication_agent.py`:
- `destaques_legiveis`: os `destaques` que vão ao modelo deixam de trazer as notas que valem para todo lugar aprovado
  ou só dizem que o dado falta ("verificado no OpenStreetMap", `wheelchair=não especificado`, "ruído não informado").
  As tags viram frases ("Tipo de lugar: café; culinária: sanduíches; mesas ao ar livre"). Nenhum fato é acrescentado.
- Regras novas no prompt: sem sintaxe técnica (tags, `Mo-Fr 08:00-18:00`), sem rótulo "Link:", sem repetir a mesma
  frase em cada lugar, aviso comum dito uma vez; e o motivo de cada lugar só pode vir de `destaques`.

| Communication | baseline | v2 (só destaques + regras de forma) | v3 (+ motivo só dos destaques) |
|---|---:|---:|---:|
| métricas em código | 1,00 | 1,00 | 1,00 |
| similaridade com a referência | 0,85 | 0,94 | 0,95 |
| juiz: fidelidade | 1,00 | 0,87 | 0,99 |
| juiz: cobertura | 1,00 | 0,94 | 0,99 |
| juiz: tom / clareza | 0,87 / 0,72 | 0,93 / 0,96 | 1,00 / 1,00 |
| juiz: média | 0,92 | 0,94 | 0,99 |
| juiz vs. referência | 0,26 (8 piores) | 0,38 | 0,47 (16 iguais, 1 pior) |

A v2 mostra o risco de tirar informação: com menos destaques, o modelo passou a completar o motivo com usos e
qualidades inventados ("boa opção para uma pausa", "com aulas e práticas artísticas") e a fidelidade caiu. A regra da
v3 fecha isso. As duas notas abaixo de 1 que sobraram vêm de o juiz ainda receber os fatos congelados no formato antigo
(com as tags cruas): ele trata "centro cultural" como interpretação de `amenity=arts_centre`. Rodar `congelar` de novo
põe os fatos do golden no formato novo. Experimentos no Langfuse: `comunicacao-golden-v1-prompt-v2` e `-prompt-v3`.

Relatórios completos: `resultados/nlu_ultimo.md` e `resultados/comunicacao_ultimo.md`. Os experimentos ficam no Langfuse
(datasets `bubbles-nlu-golden-v1` e `bubbles-comunicacao-golden-v1`), para comparar execuções lado a lado.

## Como rodar

Precisa de `DEEPSEEK_API_KEY`, do catálogo no PostgreSQL (`DB_*`) e, com `--langfuse`, das chaves do Langfuse.

```bash
python scripts/avaliacao/eval_llm.py nlu                      # local: relatório em resultados/
python scripts/avaliacao/eval_llm.py comunicacao --langfuse   # também como experimento no Langfuse
python scripts/avaliacao/eval_llm.py comunicacao --so TC-01,TC-02R --sem-juiz
python scripts/avaliacao/eval_llm.py congelar                 # refaz os fatos (mantém as referências)
python scripts/avaliacao/eval_llm.py revisao                  # regenera REVISAO.md
```

Para comparar uma mudança de prompt ou de modelo: rode com `--langfuse --nome <experimento>` antes e depois e compare
as execuções no Langfuse (Datasets → experimento). Mudou o catálogo: rode `congelar`, revise os casos cujos fatos
mudaram e ajuste as referências.

## Limitações

- **Golden rascunhado por IA (Claude).** Todo item está com `status: rascunho_ia` até um integrante revisar
  (`REVISAO.md` tem o checklist). O ideal são dois revisores por caso e a medida de concordância (kappa).
- **O juiz é o mesmo modelo que escreve a resposta** (viés de autoavaliação). Por isso as regras objetivas ficam no
  código, e o juiz avalia só tom, clareza e a comparação com a referência. Trocar o juiz por um modelo de outra
  família reduz esse viés.
- **As referências foram escritas pelo mesmo autor do golden.** O `juiz_vs_referencia` mede a distância para esse estilo,
  não uma verdade absoluta.
- **Os fatos vêm do Retrieval determinístico**; em produção o Retrieval é o agente LLM. O eval mede o Communication
  isolado, não a cadeia inteira.
- **Amostra pequena** (30 e 17 casos): diferenças de poucos centésimos entre execuções não são significativas. O DeepSeek
  com temperatura 0,2 no Communication varia de uma execução para outra.
