# DeepSeek x Qwen 2.5 local: comparativo nos agentes do Bubbles

Gerado por `scripts/avaliacao/comparar_modelos.py`. Mesmos casos e métricas para todos; o juiz é sempre o DeepSeek. Qwen via Ollama (Q4_K_M, num_ctx 16384) num Apple M4 com 24 GB. As notas de qualidade do Communication e da busca contam só as saídas que vieram do modelo (sem as que caíram no fallback).

- `deepseek-flash`: 2026-12-10T19:03:46+00:00, commit `8a6064f`, agentes busca, comunicacao, grupo, nlu
- `qwen2.5_14b`: 2026-12-10T20:05:48+00:00, commit `8a6064f`, agentes busca, comunicacao, grupo, nlu
- `qwen2.5_7b`: 2026-12-10T19:23:23+00:00, commit `8a6064f`, agentes busca, comunicacao, grupo, nlu

## NLU (30 pedidos do golden)

| métrica | `deepseek-flash` | `qwen2.5_14b` | `qwen2.5_7b` |
|---|---:|---:|---:|
| Ação certa (recomendar/abster/clarificar) | 1.00 | 1.00 | 0.90 |
| Exatidão dos campos | 1.00 | 0.99 | 0.96 |
| Categoria núcleo | 1.00 | 1.00 | 1.00 |
| Região | 1.00 | 1.00 | 0.92 |
| Turno | 1.00 | 1.00 | 0.96 |
| Cadeira de rodas | 1.00 | 0.96 | 0.96 |
| Erros (JSON/contrato inválido) | 0 | 0 | 3 |
| Segundos por pedido | 1.51 | 34.77 | 14.78 |
| Tokens de entrada / saída | 1350 / 253 | 1493 / 249 | 1676 / 268 |

## Communication Agent (17 casos)

| métrica | `deepseek-flash` | `qwen2.5_14b` | `qwen2.5_7b` |
|---|---:|---:|---:|
| Texto do LLM aprovado na 1ª tentativa | 1.00 | 0.53 | 0.12 |
| Caiu no formatador (sem LLM) | 0 | 1 | 14 |
| Casos com texto do LLM (base das notas abaixo) | 17 | 16 | 3 |
| Fundamentada (só fatos das evidências) | 1.00 | 1.00 | 1.00 |
| Avisos obrigatórios | 1.00 | 1.00 | – |
| Lugares na ordem | 1.00 | 1.00 | 1.00 |
| Concisão | 1.00 | 1.00 | 1.00 |
| Similaridade com a referência | 0.94 | 0.90 | 0.86 |
| Juiz: média | 0.98 | 0.95 | 0.80 |
| Segundos por resposta | 1.14 | 36.08 | 14.73 |
| Tokens de entrada / saída | 973 / 142 | 1496 / 216 | 1980 / 222 |

## Retrieval Agent com tools (12 pedidos)

| métrica | `deepseek-flash` | `qwen2.5_14b` | `qwen2.5_7b` |
|---|---:|---:|---:|
| Caiu no pipeline determinístico (FALLBACK) | 0 | 3 | 5 |
| Erros | 0 | 0 | 0 |
| Dentro do raio (sem fallback) | 0.64 | 0.92 | 0.86 |
| Juiz: sem violação (sem fallback) | 0.42 | 0.54 | 0.57 |
| Juiz: intenção atendida (sem fallback) | 0.70 | 0.75 | 0.75 |
| Juiz: média (sem fallback) | 0.58 | 0.63 | 0.66 |
| Chamadas ao LLM por busca | 4.50 | 4.17 | 5.17 |
| Segundos por busca | 4.85 | 44.78 | 25.15 |
| Tokens de entrada / saída | 11737 / 435 | 7408 / 206 | 10062 / 292 |

## Group Agent

| métrica | `deepseek-flash` | `qwen2.5_14b` | `qwen2.5_7b` |
|---|---:|---:|---:|
| Destaque aprovado na 1ª tentativa (17) | 1.00 | 0.94 | 1.00 |
| Destaque caiu no fallback | 0 | 1 | 0 |
| Destacou o card com gente no slot | 0.94 | 1.00 | 1.00 |
| Segundos por destaque | 0.94 | 9.37 | 3.23 |
| Pauta aprovada na 1ª tentativa (8) | 1.00 | 1.00 | 0.88 |
| Pauta caiu no fallback | 0 | 0 | 1 |
| Segundos por pauta | 1.46 | 15.70 | 8.49 |
