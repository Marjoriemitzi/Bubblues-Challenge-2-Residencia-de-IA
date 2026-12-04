#!/usr/bin/env python3
"""Evals das respostas da LLM (NLU e Communication) contra o golden dataset em docs/avaliacao/golden/.

Subcomandos:
  congelar     roda o Retrieval deterministico com o structured_request revisado de cada caso e grava, no golden
               do Communication, o estado de entrada (evidencias auditadas). Assim o eval isola o Communication:
               toda execucao recebe exatamente os mesmos fatos. So reescreve `entrada`/`fatos`; a referencia fica.
  nlu          roda o NLUAgent (DeepSeek) em cada pedido do golden e compara o structured_request campo a campo.
  comunicacao  roda o CommunicationAgent (DeepSeek) sobre os fatos congelados; avalia em codigo, por similaridade
               com a referencia e com o juiz LLM (DeepSeek, rubrica fechada).
  publicar     cria/atualiza no Langfuse os datasets bubbles-nlu-golden-v1 e bubbles-comunicacao-golden-v1.
  revisao      gera docs/avaliacao/golden/REVISAO.md (checklist por caso para a revisao humana do golden).

  python scripts/avaliacao/eval_llm.py nlu [--so TC-01,TC-19] [--langfuse] [--nome nlu-baseline]
  python scripts/avaliacao/eval_llm.py comunicacao [--so TC-01] [--sem-juiz] [--langfuse]

Saidas: docs/avaliacao/golden/resultados/<alvo>_<commit>.json e <alvo>_ultimo.md (relatorio legivel).
Precisa de DEEPSEEK_API_KEY e do catalogo no PostgreSQL (DB_*); --langfuse precisa das chaves do Langfuse.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

GOLDEN = RAIZ / "docs" / "avaliacao" / "golden"
RESULTADOS = GOLDEN / "resultados"
ARQ_NLU = GOLDEN / "nlu_golden_v1.json"
ARQ_COM = GOLDEN / "comunicacao_golden_v1.json"
ARQ_REVISADOS = RAIZ / "docs" / "avaliacao" / "structured_requests_final.json"
DATASET_NLU = "bubbles-nlu-golden-v1"
DATASET_COM = "bubbles-comunicacao-golden-v1"
# (caso base, id da variante): copias sinteticas com o raio ampliado, para exercitar o aviso de raio (ver variante_raio)
VARIANTES_RAIO = [("TC-08", "TC-08R"), ("TC-02", "TC-02R")]


def carregar_envs() -> None:
    try:
        from dotenv import load_dotenv  # noqa: PLC0415
    except ImportError:
        return
    for pasta in [Path.cwd(), RAIZ, *RAIZ.parents]:
        if (pasta / ".env").is_file():
            load_dotenv(pasta / ".env")
    os.environ.setdefault("LANGFUSE_HOST", os.environ.get("LANGFUSE_BASE_URL", ""))


def ler(arq: Path) -> Dict[str, Any]:
    return json.loads(arq.read_text(encoding="utf-8"))


def gravar(arq: Path, dados: Any) -> None:
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(dados, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def _git(*a: str) -> str:
    try:
        return subprocess.run(["git", *a], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
    except FileNotFoundError:  # container sem git: use EVAL_COMMIT
        return ""


def commit_atual() -> str:
    if os.getenv("EVAL_COMMIT"):
        return os.environ["EVAL_COMMIT"]
    sha = _git("rev-parse", "--short", "HEAD") or "sem-git"
    sujo = bool(_git("status", "--porcelain", "--", "orchestrator"))
    return sha + ("+local" if sujo else "")


def filtrar(itens: List[Dict[str, Any]], so: str | None) -> List[Dict[str, Any]]:
    if not so:
        return itens
    quer = {s.strip() for s in so.split(",")}
    return [i for i in itens if i["id"] in quer]


def categorias_do_banco() -> List[str]:
    from orchestrator.retrieval_common import _pipeline  # noqa: PLC0415

    with _pipeline()[0].conectar() as con:
        return [r[0] for r in con.execute("SELECT DISTINCT categoria FROM places WHERE categoria IS NOT NULL")]


def _dump(v: Any) -> Any:
    if hasattr(v, "model_dump"):
        return v.model_dump(mode="json")
    if isinstance(v, list):
        return [_dump(x) for x in v]
    return v


# --------------------------------------------------------------------------- congelar
def variante_raio(base: Dict[str, Any], nova: str, montar_fatos: Callable[[Dict[str, Any]], Any]) -> Dict[str, Any]:
    """Copia um caso congelado simulando a ampliacao do raio: o raio pedido fica abaixo do lugar mais distante
    e o aplicado, no dobro (como faz a busca). Na base real a ampliacao quase nunca termina com lugares aprovados,
    entao este caso sintetico e o que exercita o aviso de raio no texto."""
    entrada = json.loads(json.dumps(base["entrada"]))
    maior = max(l["distancia_km"] for l in base["fatos"]["lugares"])
    pedido = max(0.1, round(maior * 0.6, 1))
    entrada["structured_request"]["spatial_constraints"]["max_radius_km"] = pedido
    entrada["structured_request"]["request_id"] = entrada["request_id"] = f"eval-{nova}"
    entrada["search_response"]["applied_filters"].update({"radius_km": round(pedido * 2, 1), "expanded_once": True})
    fatos = montar_fatos(entrada)
    return {"id": nova, "query": base["query"], "perfil": fatos["perfil"], "entrada": entrada, "fatos": fatos,
            "resposta_referencia": "", "status": "rascunho_ia",
            "observacoes": f"variante sintetica de {base['id']}: raio pedido {pedido} km ampliado para {round(pedido * 2, 1)} km"}


def congelar(args: argparse.Namespace) -> None:
    from orchestrator.communication_agent import montar_fatos  # noqa: PLC0415
    from orchestrator.evidence_store import MemoryEvidenceStore  # noqa: PLC0415
    from orchestrator.graph import build_graph, run  # noqa: PLC0415
    from orchestrator.retrieval_pipeline import RetrievalPipeline  # noqa: PLC0415
    from orchestrator.stubs import stub_communication  # noqa: PLC0415
    from orchestrator.validation_tool import EvidenceValidator  # noqa: PLC0415

    revisados = {i["id"]: i for i in ler(ARQ_REVISADOS)["itens"]}
    personas = {p["id"]: p["persona"] for p in ler(RAIZ / "docs" / "avaliacao" / "pedidos_teste.json")}
    golden = ler(ARQ_COM) if ARQ_COM.exists() else {"itens": []}
    antigos = {i["id"]: i for i in golden["itens"]}
    retrieval = RetrievalPipeline(validator=EvidenceValidator(store=MemoryEvidenceStore()))
    itens = []
    for cid, rev in revisados.items():
        if rev["acao_esperada"] != "recomendar" or (args.so and cid not in args.so.split(",")):
            if cid in antigos:
                itens.append(antigos[cid])
            continue
        sr = rev["structured_request"]
        grafo = build_graph(nlu=lambda s, sr=sr: {"structured_request": sr, "note": "golden"},
                            retrieval=retrieval, communication=stub_communication)
        estado = run(grafo, "(nao usado)", sr["request_id"])
        entrada = {k: _dump(estado.get(k)) for k in ("structured_request", "search_response", "evidence_records")}
        entrada["request_id"] = sr["request_id"]
        perfil = next((p for p in ("helena", "carla") if p in personas.get(cid, "").lower()), None)
        if perfil:  # a persona do pedido de teste define o tom esperado (o app manda user_profile)
            entrada["user_profile"] = perfil
        fatos = montar_fatos(entrada)
        anterior = antigos.get(cid, {})
        item = {
            "id": cid, "query": rev["query"], "perfil": fatos["perfil"] if fatos else None,
            "entrada": entrada, "fatos": fatos,
            "resposta_referencia": anterior.get("resposta_referencia", ""),
            "observacoes": anterior.get("observacoes", ""), "status": anterior.get("status", "rascunho_ia"),
        }
        if fatos is None:
            item["observacoes"] = "sem evidencia aprovada: o Communication usa o formatador (nao entra no eval da LLM)"
        itens.append(item)
        print(f"{cid}: {len(fatos['lugares']) if fatos else 0} lugares, avisos={[a['tipo'] for a in (fatos or {}).get('avisos', [])]}", flush=True)

    congelados = {i["id"]: i for i in itens}
    for base, nova in VARIANTES_RAIO:
        if base not in congelados or not congelados[base].get("fatos"):
            continue
        item = variante_raio(congelados[base], nova, montar_fatos)
        anterior = antigos.get(nova, {})
        item.update({k: anterior[k] for k in ("resposta_referencia", "status") if anterior.get(k)})
        itens = [i for i in itens if i["id"] != nova] + [item]
        print(f"{nova}: variante de {base}, avisos={[a['tipo'] for a in item['fatos']['avisos']]}", flush=True)
    golden.update({
        "nome": DATASET_COM, "versao": 1,
        "descricao": "Golden do Communication: fatos congelados (evidencias auditadas do Retrieval deterministico sobre o "
                     "catalogo real) e uma resposta de referencia por caso.",
        "congelado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"), "commit_congelamento": commit_atual(),
        "itens": sorted(itens, key=lambda i: i["id"]),
    })
    golden.setdefault("autoria", "Referencias rascunhadas por IA (Claude) seguindo as regras do prompt; precisam de revisao humana.")
    gravar(ARQ_COM, golden)
    print("escrito", ARQ_COM.relative_to(RAIZ))


# --------------------------------------------------------------------------- tarefas e avaliadores
def tarefa_nlu(nlu: Any) -> Callable[..., Dict[str, Any]]:
    def tarefa(*, item: Any, **_: Any) -> Dict[str, Any]:
        entrada = item["input"] if isinstance(item, dict) else item.input
        t0 = time.time()
        try:
            out = nlu({"request_id": f"golden-{entrada['id']}", "raw_query": entrada["query"]})
            req, nota, erro = out["structured_request"], out["note"], None
        except Exception as exc:  # noqa: BLE001
            req, nota, erro = None, "", type(exc).__name__
        return {"structured_request": req, "nota": nota, "erro": erro, "segundos": round(time.time() - t0, 2)}
    return tarefa


def avaliar_nlu(*, output: Dict[str, Any], expected_output: Dict[str, Any], **_: Any) -> list:
    from orchestrator.evals import nlu  # noqa: PLC0415

    return nlu.avaliar({"esperado": expected_output}, output["structured_request"])


def tarefa_comunicacao(agente: Any) -> Callable[..., Dict[str, Any]]:
    from orchestrator.communication import resumo_do_pedido  # noqa: PLC0415
    from orchestrator.evals.comunicacao import separar_resumo  # noqa: PLC0415

    def tarefa(*, item: Any, **_: Any) -> Dict[str, Any]:
        entrada = item["input"] if isinstance(item, dict) else item.input
        estado = dict(entrada["estado"])
        t0 = time.time()
        out = agente(estado)
        texto = out.get("final_response", "")
        return {"texto": texto, "texto_modelo": separar_resumo(texto, resumo_do_pedido(estado)),
                "nota": out.get("note", ""), "segundos": round(time.time() - t0, 2)}
    return tarefa


def avaliadores_comunicacao(embed: Callable[[str], Any] | None, juiz: Any) -> List[Callable[..., list]]:
    from orchestrator.evals import comunicacao as com  # noqa: PLC0415

    def codigo(*, input: Dict[str, Any], output: Dict[str, Any], **_: Any) -> list:  # noqa: A002
        return com.avaliar_codigo(input["fatos"], output["texto_modelo"], output["nota"])

    def semantica(*, output: Dict[str, Any], expected_output: Dict[str, Any], **_: Any) -> list:
        ref = expected_output.get("resposta_referencia")
        return [com.similaridade(output["texto_modelo"], ref, embed)] if ref and embed else []

    def julgamento(*, input: Dict[str, Any], output: Dict[str, Any], expected_output: Dict[str, Any], **_: Any) -> list:  # noqa: A002
        ref = expected_output.get("resposta_referencia")
        return com.julgar(juiz, input["fatos"], ref, output["texto_modelo"]) if ref and juiz else []

    return [codigo, semantica, julgamento]


# --------------------------------------------------------------------------- execucao local e Langfuse
def _para_langfuse(fn: Callable[..., list]) -> Callable[..., list]:
    from langfuse import Evaluation  # noqa: PLC0415

    def ev(**kw: Any) -> list:
        return [Evaluation(name=n.nome, value=n.valor, comment=n.comentario) for n in fn(**kw)]
    ev.__name__ = getattr(fn, "__name__", "avaliador")
    return ev


def _medias_run(nomes_vistos: List[str]) -> List[Callable[..., Any]]:
    from langfuse import Evaluation  # noqa: PLC0415

    def media_de(nome: str) -> Callable[..., Any]:
        def run_ev(*, item_results: Any, **_: Any) -> Any:
            v = [e.value for r in item_results for e in r.evaluations if e.name == nome and e.value is not None]
            return Evaluation(name=f"media_{nome}", value=sum(v) / len(v), comment=f"n={len(v)}") if v else []
        return run_ev
    return [media_de(n) for n in nomes_vistos]


def executar(alvo: str, casos: List[Dict[str, Any]], tarefa: Callable[..., Dict[str, Any]],
             avaliadores: List[Callable[..., list]], args: argparse.Namespace, meta: Dict[str, str]) -> None:
    linhas = []
    if args.langfuse:
        from langfuse import get_client  # noqa: PLC0415

        lf = get_client()
        publicar_datasets(lf, so=alvo)
        dataset = lf.get_dataset(DATASET_NLU if alvo == "nlu" else DATASET_COM)
        quer = {c["id"] for c in casos}
        dataset.items = [i for i in dataset.items if (i.input or {}).get("id") in quer]
        nomes = ["nlu_acao_correta", "nlu_exatidao_campos", "nlu_categoria_nucleo", "nlu_categorias_precisao"] if alvo == "nlu" else \
            ["com_fundamentada", "com_usou_llm", "com_lugares_na_ordem", "com_avisos", "com_concisao", "com_abertura_direta",
             "com_similaridade_referencia", "juiz_media", "juiz_vs_referencia", "juiz_fidelidade", "juiz_tom"]
        res = dataset.run_experiment(
            name=args.nome, run_name=f"{args.nome}-{meta['commit']}", description=f"Eval do {alvo} contra o golden v1",
            task=tarefa, evaluators=[_para_langfuse(a) for a in avaliadores], run_evaluators=_medias_run(nomes),
            max_concurrency=1, metadata=meta,
        )
        lf.flush()
        for r in res.item_results:
            linhas.append({"id": (r.item.input or {}).get("id"), "output": r.output,
                           "notas": [{"nome": e.name, "valor": e.value, "comentario": e.comment} for e in r.evaluations],
                           "trace_id": getattr(r, "trace_id", None)})
    else:
        for caso in casos:
            item = {"input": caso["_input"], "expected_output": caso["_esperado"]}
            saida = tarefa(item=item)
            notas = []
            for a in avaliadores:
                notas += a(input=item["input"], output=saida, expected_output=item["expected_output"])
            linhas.append({"id": caso["id"], "output": saida,
                           "notas": [{"nome": n.nome, "valor": n.valor, "comentario": n.comentario} for n in notas]})
            resumo = " ".join(f"{n.nome.split('_', 1)[1]}={n.valor:.2f}" for n in notas if n.nome in (
                "nlu_acao_correta", "nlu_exatidao_campos", "com_fundamentada", "com_similaridade_referencia", "juiz_media"))
            print(f"{caso['id']}: {resumo} ({saida['segundos']}s)", flush=True)
    relatorio(alvo, linhas, casos, meta)


def relatorio(alvo: str, linhas: List[Dict[str, Any]], casos: List[Dict[str, Any]], meta: Dict[str, str]) -> None:
    por_metrica: Dict[str, List[float]] = {}
    for l in linhas:
        for n in l["notas"]:
            por_metrica.setdefault(n["nome"], []).append(n["valor"])
    medias = {k: round(sum(v) / len(v), 4) for k, v in sorted(por_metrica.items())}
    gravar(RESULTADOS / f"{alvo}_{meta['commit']}.json", {"metadata": meta, "medias": medias, "itens": linhas})

    queries = {c["id"]: c.get("query", "") for c in casos}
    md = [f"# Eval do {alvo.upper()} contra o golden v1", "",
          f"Gerado por `scripts/avaliacao/eval_llm.py {alvo}` em {meta['data']} (commit `{meta['commit']}`, modelo `{meta['modelo']}`).", "",
          "## Médias", "", "| métrica | média | n |", "|---|---:|---:|"]
    md += [f"| {k} | {v:.2f} | {len(por_metrica[k])} |" for k, v in medias.items()]
    md += ["", "## Por caso", ""]
    for l in linhas:
        ruins = [n for n in l["notas"] if n["valor"] is not None and n["valor"] < 1 and not n["nome"].startswith(("juiz_media", "com_similaridade"))]
        md.append(f"### {l['id']}")
        if queries.get(l["id"]):
            md.append(f"> {queries[l['id']]}")
        destaque = [n for n in l["notas"] if n["nome"] in ("com_similaridade_referencia", "juiz_media")]
        if destaque:
            md.append("- " + " · ".join(f"{n['nome']} = {n['valor']:.2f}" for n in destaque))
        md += [f"- **{n['nome']}** = {n['valor']:.2f}: {n['comentario']}" for n in ruins] or ["- tudo certo"]
        if alvo == "comunicacao":
            md += ["", "<details><summary>texto do modelo</summary>", "", l["output"].get("texto_modelo", ""), "", "</details>"]
        md.append("")
    (RESULTADOS / f"{alvo}_ultimo.md").write_text("\n".join(md), encoding="utf-8")
    print("\nMédias:", json.dumps(medias, ensure_ascii=False))
    print("escrito", (RESULTADOS / f"{alvo}_ultimo.md").relative_to(RAIZ))


def _meta(alvo: str, modelo: str) -> Dict[str, str]:
    return {"alvo": alvo, "commit": commit_atual(), "modelo": modelo, "golden": "v1",
            "data": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "juiz": modelo if alvo == "comunicacao" else "-"}


def cmd_nlu(args: argparse.Namespace) -> None:
    from orchestrator.llm_client import LLMClient  # noqa: PLC0415
    from orchestrator.nlu_agent import NLUAgent  # noqa: PLC0415

    casos = filtrar(ler(ARQ_NLU)["itens"], args.so)
    for c in casos:
        c["_input"], c["_esperado"] = {"id": c["id"], "query": c["query"]}, c["esperado"]
    llm = LLMClient()
    nlu = NLUAgent(llm, categorias_do_banco())
    meta = _meta("nlu", llm.model)
    executar("nlu", casos, tarefa_nlu(nlu), [avaliar_nlu], args, meta)


def cmd_comunicacao(args: argparse.Namespace) -> None:
    from orchestrator.communication_agent import CommunicationAgent  # noqa: PLC0415
    from orchestrator.llm_client import LLMClient  # noqa: PLC0415

    casos = [c for c in filtrar(ler(ARQ_COM)["itens"], args.so) if c.get("fatos")]
    for c in casos:
        c["_input"] = {"id": c["id"], "estado": c["entrada"], "fatos": c["fatos"]}
        c["_esperado"] = {"resposta_referencia": c.get("resposta_referencia", ""), "perfil": c.get("perfil")}
    llm = LLMClient()
    juiz = None if args.sem_juiz else LLMClient()
    embed = None
    if not args.sem_similaridade:
        from orchestrator.retrieval_common import _pipeline  # noqa: PLC0415

        emb = _pipeline()[1]
        modelo = emb.carregar_modelo()
        embed = lambda t: emb.gerar_embedding_consulta(t, modelo)  # noqa: E731
    meta = _meta("comunicacao", llm.model)
    executar("comunicacao", casos, tarefa_comunicacao(CommunicationAgent(llm)), avaliadores_comunicacao(embed, juiz), args, meta)


# --------------------------------------------------------------------------- Langfuse
def publicar_datasets(lf: Any, so: str | None = None) -> None:
    """Cria/atualiza os datasets (ids fixos: rodar de novo atualiza em vez de duplicar)."""
    if so in (None, "nlu"):
        g = ler(ARQ_NLU)
        lf.create_dataset(name=DATASET_NLU, description=g["descricao"], metadata={"autoria": g["autoria"], "versao": g["versao"]})
        for c in g["itens"]:
            lf.create_dataset_item(dataset_name=DATASET_NLU, id=f"{DATASET_NLU}-{c['id']}", input={"id": c["id"], "query": c["query"]},
                                   expected_output=c["esperado"],
                                   metadata={"tipo_pedido": c["tipo_pedido"], "status": c["status"], "observacoes": c["observacoes"]})
    if so in (None, "comunicacao"):
        g = ler(ARQ_COM)
        lf.create_dataset(name=DATASET_COM, description=g["descricao"], metadata={"autoria": g["autoria"], "versao": g["versao"]})
        for c in g["itens"]:
            if not c.get("fatos"):
                continue
            lf.create_dataset_item(dataset_name=DATASET_COM, id=f"{DATASET_COM}-{c['id']}",
                                   input={"id": c["id"], "estado": c["entrada"], "fatos": c["fatos"]},
                                   expected_output={"resposta_referencia": c["resposta_referencia"], "perfil": c["perfil"]},
                                   metadata={"status": c["status"], "observacoes": c["observacoes"]})
    lf.flush()


def cmd_revisao(_: argparse.Namespace) -> None:
    """Gera docs/avaliacao/golden/REVISAO.md: um caso por bloco, para o time revisar e mudar o status."""
    from orchestrator.evals.nlu import CAMPOS as CAMPOS_NLU  # noqa: PLC0415

    nlu_g, com_g = ler(ARQ_NLU), ler(ARQ_COM)
    md = ["# Revisão do golden dataset v1", "",
          "Gerado por `python scripts/avaliacao/eval_llm.py revisao`. Para cada caso: confira o esperado, corrija no JSON "
          "(`nlu_golden_v1.json` / `comunicacao_golden_v1.json`) e troque `status` de `rascunho_ia` para `revisado`. "
          "Anote divergências em `observacoes`. Dois revisores por caso permitem medir concordância (kappa).", "",
          f"Status — NLU: {sum(i['status'] == 'revisado' for i in nlu_g['itens'])}/{len(nlu_g['itens'])} revisados · "
          f"Communication: {sum(i['status'] == 'revisado' for i in com_g['itens'] if i.get('fatos'))}/"
          f"{sum(1 for i in com_g['itens'] if i.get('fatos'))} revisados", "", "## NLU", ""]
    for i in nlu_g["itens"]:
        e = i["esperado"]
        md += [f"### {i['id']} · {i['tipo_pedido']} · `{i['status']}`", f"> {i['query']}", "",
               f"- [ ] ação: **{e['acao']}**"]
        if e["acao"] == "recomendar":
            md.append(f"- [ ] categorias: núcleo {e['categorias_nucleo']} · aceitas {e['categorias_aceitas']}")
            md.append("- [ ] " + " · ".join(f"{k}: {e[k]!r}" for k in CAMPOS_NLU if k in e))
        if i.get("observacoes"):
            md.append(f"- nota: {i['observacoes']}")
        md.append("")
    md += ["## Communication", "", "Os fatos vêm do catálogo real (Retrieval determinístico) e ficam congelados. "
           "Confira se a referência só usa os fatos, cita os lugares na ordem com distância e link, traz os avisos "
           "e tem o tom do perfil.", ""]
    for i in com_g["itens"]:
        if not i.get("fatos"):
            continue
        f = i["fatos"]
        md += [f"### {i['id']} · perfil `{i['perfil']}` · `{i['status']}`", f"> {i['query']}", ""]
        if i.get("observacoes"):
            md.append(f"_{i['observacoes']}_\n")
        md.append("**Fatos:**")
        md += [f"{l['posicao']}. {l['nome']} — {l['distancia_km']} km — "
               + "; ".join(d for d in l["destaques"] if not d.startswith(("Estabelecimento", "Nível"))) for l in f["lugares"]]
        md += [f"- aviso **{a['tipo']}**: {a['texto']}" for a in f["avisos"]]
        md += ["", "**Referência:**", "", "```text", i["resposta_referencia"], "```", "",
               "- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada", ""]
    (GOLDEN / "REVISAO.md").write_text("\n".join(md), encoding="utf-8")
    print("escrito", (GOLDEN / "REVISAO.md").relative_to(RAIZ))


def cmd_publicar(_: argparse.Namespace) -> None:
    from langfuse import get_client  # noqa: PLC0415

    publicar_datasets(get_client())
    print(f"datasets publicados: {DATASET_NLU}, {DATASET_COM}")


def main() -> None:
    carregar_envs()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("congelar")
    p.add_argument("--so")
    for nome in ("nlu", "comunicacao"):
        p = sub.add_parser(nome)
        p.add_argument("--so", help="ids separados por virgula")
        p.add_argument("--langfuse", action="store_true", help="roda como experimento do Langfuse (publica o dataset antes)")
        p.add_argument("--nome", default=f"{nome}-golden-v1")
        if nome == "comunicacao":
            p.add_argument("--sem-juiz", action="store_true")
            p.add_argument("--sem-similaridade", action="store_true")
    sub.add_parser("publicar")
    sub.add_parser("revisao")
    args = ap.parse_args()
    {"congelar": congelar, "nlu": cmd_nlu, "comunicacao": cmd_comunicacao, "publicar": cmd_publicar,
     "revisao": cmd_revisao}[args.cmd](args)


if __name__ == "__main__":
    main()
