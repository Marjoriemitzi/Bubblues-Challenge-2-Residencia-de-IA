# Busca favorecendo Slots de Pareamento em formação: antes e depois

Branch `feat/busca-slot-aberto` (a partir de `feat/regioes-e-avaliacao-busca`, `3fd1825`). Medidas
principais no modo `deterministic`; juiz LLM e convergência sequencial também no modo `llm` (DeepSeek,
`deepseek-flash`), nas seções finais.

## O que mudou

A busca consulta, para os candidatos que ela já achou **dentro do raio do Membro**, se há um Slot de
Pareamento `em_formacao`, com vaga e com o check-in ainda fechado, no **mesmo local, dia e turno** do pedido.
Esses locais ganham um **bônus de ordenação pequeno**: 0,02 + 0,005 por pessoa já no slot, com teto de 0,035.

- O bônus só muda a ordem. Candidatos, filtros duros (categoria, acessibilidade, ruído), score, decomposição
  e gate de auditoria (RNF01) ficam iguais. Nenhum local entra na lista por causa do bônus.
- Um local só passa à frente de outro cujo score da fórmula seja no máximo 0,035 maior (quase empate). Um
  local claramente mais aderente nunca perde o lugar por causa de um grupo em formação.
- Não vale no raio ampliado: um slot além do raio pedido pelo Membro não ganha bônus.
- O registro de evidência (`evidencias_busca`) guarda o bônus aplicado (`prioridade.bonus_ordenacao`).
- O card mostra só a contagem ("2 pessoas já entraram"), nunca quem são.
- Para desligar o sinal: `BUSCA_FAVORECER_SLOT_ABERTO=false`.

## Por que duas medidas

A medida antiga (`convergencia`) roda cada Membro **de forma independente**, sem nenhum slot no banco. Nela,
o sinal não tem efeito por construção, e os números ficam **idênticos** antes e depois. Isso confirma que,
sem grupos em formação, a busca é exatamente a mesma:

| Grupo | Grupo de 3 entre 5, 1º card (antes → depois) | Ao acaso (antes → depois) |
|---|---|---|
| G-01 | 100% → 100% | 41% → 41% |
| G-02 | 100% → 100% | 63% → 63% |
| G-03 | 100% → 100% | 62% → 62% |
| G-04 | 69% → 69% | 19% → 19% |
| G-05 | 100% → 100% | 55% → 55% |
| G-06 | 28% → 28% | 9% → 9% |

Fontes: `convergencia_deterministic_3fd1825.json` (antes) e `convergencia_deterministic_slot-aberto.json`
(depois).

Para medir o efeito, foi criada a simulação `--sequencial`. Cinco Membros chegam **um por vez**, cada um com
uma frase sorteada do grupo, na sua região. Cada um busca, escolhe um card e entra no slot dele (em memória,
nada é gravado no banco), e o próximo já vê esses slots. O resultado é a fração das simulações em que algum
slot junta 3 pessoas. Foram 40 simulações por grupo, com as **mesmas chegadas** (mesmas sementes) nas duas
rodadas.

```bash
python scripts/avaliacao/avaliar_busca.py convergencia --modo deterministic --sequencial --sem-slot-aberto --simulacoes 40
python scripts/avaliacao/avaliar_busca.py convergencia --modo deterministic --sequencial --simulacoes 40
```

## Resultado: chance de formar grupo (Membros em sequência)

| Grupo | Desejo | 1º card: sem sinal → com sinal | Card ao acaso: sem → com |
|---|---|---|---|
| G-01 | café tranquilo na Asa Sul, sábado à tarde | 100% → 100% | 40% → **52%** |
| G-02 | parque em Ceilândia, domingo de manhã | 100% → 100% | 42% → 42% |
| G-03 | bar de jogos em Taguatinga, sexta à noite | 100% → 100% | 65% → 65% |
| G-04 | espaço cultural no Plano Piloto, sábado à tarde | 80% → **98%** | 25% → **32%** |
| G-05 | café acessível em Águas Claras, à tarde | 100% → 100% | 45% → 45% |
| G-06 | café tranquilo à tarde, sem região, RAs vizinhas | 25% → **38%** | 8% → 8% |

- **G-06** (o caso que motivou a mudança): a chance de formar grupo quando cada um pega o 1º card sobe de 25%
  para 38%. Ainda é baixa: com o bônus mínimo, o slot só sobe quando o local já está entre os candidatos do
  Membro e quase empatado com o melhor. RAs vizinhas com poucos cafés em comum continuam difíceis. Subir
  isso mais exigiria um bônus maior, o que deturparia a busca (decisão: manter mínimo).
- **G-01 a G-05 não pioram** em nenhuma das duas escolhas. G-04, o grupo com mais slots distintos, é o que
  mais ganha.

Fontes: `sequencial_sem_slot_deterministic_slot-aberto.json` e `sequencial_com_slot_deterministic_slot-aberto.json`
(e os `_ultimo.md`).

## Aderência (sem juiz LLM: comparação em código)

Para cada Membro da simulação com sinal, o 1º card foi comparado com o 1º card da **mesma busca sem nenhum
slot** (rodada com o Membro escolhendo o 1º card):

| Grupo | 1º card igual ao sem slots | km a mais (média / máx) | Score da fórmula a menos (máx) |
|---|---|---|---|
| G-01 | 88% | −0,13 / 0,00 | 0,0014 |
| G-02 | 100% | 0,00 / 0,00 | 0,0000 |
| G-03 | 74% | 0,02 / 0,14 | 0,0204 |
| G-04 | 82% | −0,23 / 0,00 | 0,0067 |
| G-05 | 81% | 0,00 / 0,06 | 0,0335 |
| G-06 | 90% | 0,03 / 1,34 | 0,0107 |

- Quando o 1º card muda, o novo tem **score da fórmula no máximo 0,034 menor**: dentro do teto do bônus, como
  esperado. A distância quase não muda. Às vezes o local com slot é até mais perto (média negativa), e o
  pior caso é 1,3 km a mais, ainda dentro do raio do Membro. Com a escolha ao acaso, o pior caso é 2,0 km.
- A categoria e os filtros duros não mudam (são os mesmos candidatos da busca). Acessibilidade e ruído
  continuam garantidos pela consulta e pelo gate.

## Juiz LLM com e sem slots abertos (comparação pareada)

`python scripts/avaliacao/avaliar_busca.py juiz --modo <modo> --slots-vizinhos`

Para cada um dos 12 casos: busca sem slots; põe 2 pessoas em slots dos locais 4 a 6 da mesma busca (os logo
abaixo do top-3, que o bônus poderia subir); busca de novo com o sinal, com a **mesma intenção**. As duas
listas passam pelas mesmas notas de código e pelo mesmo juiz (`deepseek-flash`, temperatura 0).

| Nota | deterministic: sem → com | llm: sem → com |
|---|---|---|
| `juiz_media` | 0,66 → 0,68 | 0,58 → 0,61 |
| `juiz_pedido` | 0,66 → 0,69 | 0,54 → 0,59 |
| `juiz_perfil` | 0,69 → 0,75 | 0,64 → 0,70 |
| `juiz_intencao` | 0,78 → 0,81 | 0,73 → 0,68 |
| `juiz_conjunto` | 0,50 → 0,47 | 0,41 → 0,45 |
| `juiz_sem_violacao` | 0,70 → 0,70 | 0,45 → 0,42 |
| `busca_dentro_do_raio` | 0,93 → 0,93 | 0,73 → 0,70 |
| `busca_acessibilidade_exigida` | 1,00 → 1,00 | 1,00 → 1,00 |

- Mesmo com slots plantados logo abaixo do top-3 (o pior caso para a aderência), a média do juiz não cai:
  sobe 0,02 a 0,03. A lista mudou em 7 de 12 casos (deterministic) e 8 de 12 (llm).
- As quedas no modo `llm` não vêm do bônus. Em `busca_dentro_do_raio`, a queda é do J-05, cuja lista com
  sinal não tem nenhum local com slot: é variação do agente LLM entre duas execuções. Em
  `juiz_sem_violacao`, a queda é do J-03 e a violação apontada é de **horário** (o OSM não informa que os
  bares abrem sexta à noite). Ela já aparecia em 2 dos 3 locais sem o sinal; mesmo assim, a média do juiz
  nesse caso subiu de 0,46 para 0,56.
- Acessibilidade exigida continua 100% nos dois modos.

Fontes: `juiz_slots_vizinhos_{deterministic,llm}_slot-aberto.json` (e `_ultimo.md`).

## Convergência sequencial no modo `llm` (G-04 e G-06, 10 simulações)

| Grupo | 1º card: sem → com | Ao acaso: sem → com |
|---|---|---|
| G-04 | 100% → 100% | 70% → 70% |
| G-06 | 50% → 50% | 10% → 10% |

Com o agente LLM, a convergência já parte mais alta (G-06: 50% contra 25% no determinístico) e o sinal
mínimo não muda a chance de grupo nessas 10 simulações. No G-06, o 1º card ficou igual ao da busca sem slots
em 94% das vezes. A coluna "score a menos" do modo llm (até 0,08 no G-04) não vem do bônus: o 1º card é o
**mesmo** local; o que muda é o texto de consulta que o agente escreve a cada execução, e com ele a
similaridade.

Fontes: `sequencial_{sem,com}_slot_llm_slot-aberto.json`.

## Conclusão

O sinal ajuda onde a busca determinística deixa locais quase empatados (G-06: 25% → 38%; G-04: 80% → 98%) e
não deturpa a busca: o juiz LLM não piora com slots plantados logo abaixo do top-3, e G-01 a G-05 não pioram
em nenhuma medida. No modo `llm`, o efeito sobre a convergência foi nulo nesta amostra pequena.
