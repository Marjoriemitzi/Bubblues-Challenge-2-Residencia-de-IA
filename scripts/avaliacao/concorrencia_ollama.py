"""Concorrência no Ollama local: 1, 2 e 4 pedidos de NLU simultâneos por modelo Qwen (ver docs/adr/0004).

  python scripts/avaliacao/concorrencia_ollama.py
"""
import json, sys, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ)); sys.path.insert(0, str(RAIZ / "scripts" / "avaliacao"))
import comparar_modelos as cm, eval_llm as ev
ev.carregar_envs()
from orchestrator.nlu_agent import NLUAgent
casos = ev.ler(ev.ARQ_NLU)["itens"]
cats = ev.categorias_do_banco()
res = {}
for modelo in ["qwen2.5:7b", "qwen2.5:14b"]:
    cm.cliente(modelo).chat([{"role": "user", "content": "Responda só: ok"}], max_tokens=200)  # carrega o modelo
    for n in (1, 2, 4):
        def um(i):
            llm = cm.cliente(modelo); t = time.time()
            NLUAgent(llm, cats)({"request_id": f"c{i}", "raw_query": casos[i]["query"]})
            return time.time() - t
        t0 = time.time()
        with ThreadPoolExecutor(n) as p:
            tempos = list(p.map(um, range(n)))
        res[f"{modelo} x{n}"] = {"parede_s": round(time.time() - t0, 1), "por_pedido_s": [round(x, 1) for x in tempos]}
        print(modelo, n, res[f"{modelo} x{n}"], flush=True)
json.dump(res, open(RAIZ / "docs/avaliacao/modelos/resultados/concorrencia_ollama.json", "w"), indent=1)
