# Avaliação offline da busca e do pareamento

Ferramentas para teste e comparação de versões. **Não rodam a cada pedido.** Usam o mesmo caminho da API
(`DiscoveryService`: NLU → grafo → VerifiedVenue), com pedidos e Perfis Base sintéticos (nenhum dado de Membro
real, RNF02).

```bash
python scripts/avaliacao/avaliar_busca.py juiz [--so J-01,J-04] [--juiz-modelo <modelo>]
python scripts/avaliacao/avaliar_busca.py convergencia [--rodadas 2] [--modo llm|deterministic]
```

Precisa de `DEEPSEEK_API_KEY` (com saldo) e do catálogo no PostgreSQL (`DB_*`). Resultados vão para
`resultados/<alvo>_<modo>_<commit>.json` e `resultados/<alvo>_<modo>_ultimo.md`.

## `juiz`: LLM-as-a-judge

Casos em `casos_juiz_v1.json` (12 pedidos, RAs dentro e fora do Plano Piloto, acessibilidade, ruído e turnos).
A avaliação tem duas camadas:

- **Código:** a busca devolveu resultado? Os locais respeitam o raio? Quando há cadeira de rodas, todos são
  acessíveis?
- **Juiz LLM** (temperatura 0, rubrica fechada, notas de 1 a 5 normalizadas para 0 a 1):
  - por local: aderência ao pedido, aderência ao perfil e restrições violadas (acessibilidade, ruído, região,
    horário, categoria);
  - no conjunto: se a interpretação foi fiel e se o trio é útil.

O juiz padrão é o mesmo modelo que interpreta e busca. Isso gera viés de autoavaliação, então as regras
objetivas ficam no código e o modelo do juiz pode ser trocado com `--juiz-modelo`.

## `convergencia`: pedidos parecidos chegam ao mesmo grupo?

O grupo só se forma quando os Membros escolhem o mesmo **local, dia e turno** (ADR-0003). Em
`grupos_convergencia_v1.json`, cada grupo tem 5 jeitos de escrever o mesmo desejo, e cada frase roda N vezes.

| Métrica | O que mede |
|---|---|
| Mesma frase: top-1 igual | Estabilidade (temperatura e não determinismo do LLM) |
| Algum slot em comum | Frases diferentes têm pelo menos um card igual |
| Par (1º card / ao acaso) | Chance de 2 Membros caírem no mesmo slot |
| Grupo de 3 entre 5 | Simulação: 5 Membros com frases do grupo; chance de algum slot juntar o quórum |

### Resultado atual (modo determinístico)

Veja `resultados/convergencia_deterministic_ultimo.md`.

- **Mesmo desejo, mesma região citada (G-01 a G-05):** a mesma frase devolve sempre os mesmos cards. Frases
  diferentes compartilham cards em 70% a 100% dos pares. Se cada Membro pega o 1º card, 5 Membros formam um
  grupo de 3 em quase todos os grupos (G-04, cultura, fica em 69%).
- **Mesmo desejo, sem citar região, Membros em RAs vizinhas (G-06):** chance de par de 0% a 3%. A busca é
  centrada na região de cada Membro, e locais diferentes nunca viram o mesmo slot.

### Ainda falta

Rodar o modo `llm` (NLU e busca com DeepSeek) e o `juiz`: a conta do DeepSeek estava sem saldo (HTTP 402) quando
estas ferramentas foram criadas.

## `convergencia --sequencial`: Membros chegando um por vez

Cada Membro busca, escolhe um card e entra no slot dele (em memória, sem gravar no banco); o próximo já vê
esses slots. Com `--sem-slot-aberto`, a busca ignora os slots (linha de base). Mede a chance de formar grupo
e quanto o 1º card mudou em relação à busca sem slots (local, km, score). Antes e depois do sinal de slot
aberto: `resultados/slot_aberto_antes_depois.md`.
