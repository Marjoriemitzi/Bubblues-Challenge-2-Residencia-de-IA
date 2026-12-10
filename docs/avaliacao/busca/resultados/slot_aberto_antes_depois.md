# Busca favorecendo Slots de Pareamento em formação: antes e depois

Branch `feat/busca-slot-aberto` (a partir de `feat/regioes-e-avaliacao-busca`, `3fd1825`). Modo
`deterministic` (sem DeepSeek: a conta estava sem saldo, então o `juiz` não rodou; a aderência foi medida em
código, ver abaixo).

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

## Ainda falta

- Rodar o `juiz` (LLM-as-a-judge) antes e depois quando o DeepSeek tiver saldo:
  `python scripts/avaliacao/avaliar_busca.py juiz` nas duas versões.
- Rodar `--sequencial` no modo `llm`.
