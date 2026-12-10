#!/usr/bin/env python3
"""DeepSeek (API) x Qwen 2.5 local (Ollama) nos 4 agentes LLM do Bubbles: mesmos casos, mesmas métricas.

Cada agente roda IGUAL ao de produção; só o LLM muda. Avaliações (todas já usadas no projeto):
  nlu          golden de 30 pedidos (docs/avaliacao/golden/nlu_golden_v1.json): structured_request campo a campo.
  comunicacao  golden de 17 casos com evidências congeladas: verificação em código (fundamentada, avisos, ordem,
               concisão), similaridade com a referência e juiz LLM (rubrica fechada).
  busca        12 pedidos do juiz (docs/avaliacao/busca/casos_juiz_v1.json) com o Retrieval Agent (tool calling)
               no modelo avaliado. A intenção é a MESMA para todos (NLU DeepSeek, congelada), para isolar a busca.
               Notas em código (raio, acessibilidade, categoria...) + juiz. Conta quantas vezes o agente caiu no
               pipeline determinístico (FALLBACK): com fallback, a lista é a do pipeline e não do modelo.
  grupo        destaque (17 estados do golden de comunicação, 2 pessoas no slot do 2º card) e Pauta Quebra-Gelo
               (8 grupos sintéticos): aprovação pela verificação em código na 1ª tentativa e uso do fallback.

Juiz: sempre o DeepSeek, para todos os modelos (viés de autopreferência possível: o relatório separa as notas
em código, que não têm juiz). Latência e tokens por chamada vêm do próprio LLMClient.

  python scripts/avaliacao/comparar_modelos.py --modelos deepseek-flash,qwen2.5:7b,qwen2.5:14b
  python scripts/avaliacao/comparar_modelos.py --modelos qwen2.5:7b --agentes nlu,grupo --so 5   # rápido
  python scripts/avaliacao/comparar_modelos.py --relatorio        # só refaz o .md a partir dos .json salvos

Os Qwen rodam no Ollama (OLLAMA_URL, padrão http://localhost:11434) na variante `<tag>-ctx16k`
(PARAMETER num_ctx 16384): sem isso o Ollama corta o prompt em silêncio e o Qwen seria punido injustamente.
Saídas: docs/avaliacao/modelos/resultados/<modelo>.json e docs/avaliacao/modelos/resultados/comparativo.md.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts" / "avaliacao"))

import eval_llm as ev  # noqa: E402

SAIDA = RAIZ / "docs" / "avaliacao" / "modelos" / "resultados"
ARQ_INTENCOES = SAIDA / "intencoes_busca_deepseek.json"
ARQ_JUIZ = RAIZ / "docs" / "avaliacao" / "busca" / "casos_juiz_v1.json"
OLLAMA = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")

GRUPOS_PAUTA = [
    ("café tranquilo", "Café da Mata", [("Cafés & conversas", 4), ("Livros & leitura", 2), ("Jogos de tabuleiro", 1)]),
    ("jogos de tabuleiro", "The Coffee", [("Jogos de tabuleiro", 3), ("Games & tecnologia", 2), ("Música", 1)]),
    ("caminhada leve", "Parque da Cidade", [("Natureza & trilhas", 3), ("Fotografia", 2), ("Cafés & conversas", 2)]),
    ("leitura", "Biblioteca Nacional", [("Livros & leitura", 5), ("Cinema & séries", 3)]),
    ("piquenique", "Parque Olhos d'Água", [("Gastronomia", 3), ("Pets", 2), ("Natureza & trilhas", 2), ("Música", 1)]),
    ("vôlei", "Quadra da 308 Sul", [("Esportes", 6), ("Música", 2)]),
    ("museu", "Museu Nacional", [("Arte & museus", 3), ("História", 3), ("Fotografia", 1)]),
    ("conversa", "Praça dos Cristais", [("Idiomas", 2), ("Viagens", 2), ("Cafés & conversas", 1)]),
]


# ------------------------------------------------------------------------------------------- clientes
def cliente(modelo: str) -> Any:
    from orchestrator.llm_client import LLMClient  # noqa: PLC0415

    if modelo.startswith("deepseek"):
        return LLMClient(model=modelo)
    from openai import OpenAI  # noqa: PLC0415

    tag = modelo if modelo.endswith("-ctx16k") else f"{modelo}-ctx16k"
    llm = LLMClient(client=OpenAI(base_url=f"{OLLAMA}/v1", api_key="ollama", timeout=900, max_retries=0),
                    model=tag, timeout=900)
    llm.reasoning_effort = None  # parâmetro do DeepSeek; o Ollama não o tem
    return llm


class Medidor:
    """Tokens e chamadas gastos por um trecho (delta do `uso` do LLMClient)."""

    def __init__(self, llm: Any):
        self.llm, self.antes = llm, llm.uso.como_dict()

    def delta(self) -> Dict[str, int]:
        agora = self.llm.uso.como_dict()
        return {k: agora[k] - self.antes[k] for k in ("chamadas", "prompt_tokens", "completion_tokens")}


def _notas(ns: List[Any]) -> List[Dict[str, Any]]:
    return [{"nome": n.nome, "valor": n.valor, "comentario": n.comentario} for n in ns]


def _tentativas(nota: str) -> Optional[int]:
    m = re.search(r"tentativas=(\d+)", nota or "")
    return int(m.group(1)) if m else None


# ------------------------------------------------------------------------------------------- agentes
def rodar_nlu(llm: Any, so: Optional[int]) -> List[Dict[str, Any]]:
    from orchestrator.nlu_agent import NLUAgent  # noqa: PLC0415

    casos = ev.ler(ev.ARQ_NLU)["itens"][:so]
    tarefa = ev.tarefa_nlu(NLUAgent(llm, ev.categorias_do_banco()))
    out = []
    for c in casos:
        m = Medidor(llm)
        saida = tarefa(item={"input": {"id": c["id"], "query": c["query"]}})
        notas = ev.avaliar_nlu(output=saida, expected_output=c["esperado"])
        out.append({"id": c["id"], "segundos": saida["segundos"], "erro": saida["erro"], "uso": m.delta(),
                    "nota_agente": saida["nota"], "notas": _notas(notas)})
        print(f"  nlu {c['id']}: acao={next((n.valor for n in notas if n.nome == 'nlu_acao_correta'), None)} "
              f"campos={next((round(n.valor, 2) for n in notas if n.nome == 'nlu_exatidao_campos'), '-')} "
              f"({saida['segundos']}s){' ERRO ' + saida['erro'] if saida['erro'] else ''}", flush=True)
    return out


def rodar_comunicacao(llm: Any, juiz: Any, embed: Any, so: Optional[int]) -> List[Dict[str, Any]]:
    from orchestrator.communication_agent import CommunicationAgent  # noqa: PLC0415

    casos = [c for c in ev.ler(ev.ARQ_COM)["itens"] if c.get("fatos")][:so]
    tarefa = ev.tarefa_comunicacao(CommunicationAgent(llm))
    avaliadores = ev.avaliadores_comunicacao(embed, juiz)
    out = []
    for c in casos:
        entrada = {"id": c["id"], "estado": c["entrada"], "fatos": c["fatos"]}
        esperado = {"resposta_referencia": c.get("resposta_referencia", ""), "perfil": c.get("perfil")}
        m = Medidor(llm)
        saida = tarefa(item={"input": entrada})
        uso = m.delta()
        notas = []
        for a in avaliadores:
            notas += a(input=entrada, output=saida, expected_output=esperado)
        out.append({"id": c["id"], "segundos": saida["segundos"], "uso": uso, "nota_agente": saida["nota"],
                    "tentativas": _tentativas(saida["nota"]), "texto": saida["texto_modelo"], "notas": _notas(notas)})
        print(f"  com {c['id']}: {saida['nota'][:70]} ({saida['segundos']}s)", flush=True)
    return out


def intencoes_fixas(casos: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Intenção de cada pedido do juiz pelo NLU DeepSeek, gravada uma vez: todos os modelos buscam a mesma."""
    if ARQ_INTENCOES.is_file():
        return json.loads(ARQ_INTENCOES.read_text(encoding="utf-8"))
    from backend.app.schemas.member import MemberProfileSchema  # noqa: PLC0415
    from backend.app.services.orchestrator_adapter import DiscoveryService  # noqa: PLC0415
    from backend.app.services.slots_abertos import SemSlotsAbertos  # noqa: PLC0415

    s = DiscoveryService(slots_abertos=SemSlotsAbertos())
    fixas = {}
    for c in casos:
        perfil = MemberProfileSchema.model_validate({"name": "Membro Avaliacao", **c["perfil"]})
        fixas[c["id"]] = s.interpret_intent(c["pedido"], perfil).model_dump(by_alias=True)
    SAIDA.mkdir(parents=True, exist_ok=True)
    ARQ_INTENCOES.write_text(json.dumps(fixas, ensure_ascii=False, indent=1), encoding="utf-8")
    return fixas


def rodar_busca(llm: Any, juiz: Any, so: Optional[int]) -> List[Dict[str, Any]]:
    import orchestrator.llm_client as llm_client  # noqa: PLC0415
    from backend.app.config import get_settings  # noqa: PLC0415
    from backend.app.schemas.discovery import InterpretedIntentSchema  # noqa: PLC0415
    from backend.app.schemas.member import MemberProfileSchema  # noqa: PLC0415
    from backend.app.services import orchestrator_adapter as adapter  # noqa: PLC0415
    from backend.app.services.slots_abertos import SemSlotsAbertos  # noqa: PLC0415
    from orchestrator.evals.busca import avaliar_codigo, julgar  # noqa: PLC0415

    casos = json.loads(ARQ_JUIZ.read_text(encoding="utf-8"))["casos"]
    fixas = intencoes_fixas(casos)
    casos = casos[:so]
    os.environ["RETRIEVAL_MODE"] = "llm"
    get_settings.cache_clear()
    capturado: Dict[str, Any] = {}
    original_run, original_cls = adapter.run_graph, llm_client.LLMClient

    def run_graph(*a: Any, **k: Any) -> Any:
        capturado["estado"] = original_run(*a, **k)
        return capturado["estado"]

    adapter.run_graph = run_graph
    llm_client.LLMClient = lambda *a, **k: llm  # o Retrieval Agent pega o LLM aqui (criar_retrieval)
    out = []
    try:
        servico = adapter.DiscoveryService(slots_abertos=SemSlotsAbertos())
        for c in casos:
            perfil = MemberProfileSchema.model_validate({"name": "Membro Avaliacao", **c["perfil"]})
            intent = InterpretedIntentSchema.model_validate(fixas[c["id"]])
            m, t0, erro, venues = Medidor(llm), time.time(), None, []
            capturado.clear()
            try:
                venues = servico.recommend(intent)
            except Exception as exc:  # noqa: BLE001 - o eval registra e segue
                erro = f"{type(exc).__name__}: {str(exc)[:160]}"
            segundos, uso = round(time.time() - t0, 1), m.delta()
            trace = (capturado.get("estado") or {}).get("agent_trace") or []
            nota_ret = next((t.note for t in trace if t.agent == "retrieval"), "")
            locais = [v.model_dump(by_alias=True) for v in venues]
            pd = perfil.model_dump(by_alias=True)
            notas = avaliar_codigo(pd, fixas[c["id"]], locais)
            llm_client.LLMClient = original_cls
            try:
                notas += julgar(juiz, pd, c["pedido"], fixas[c["id"]], locais)
            finally:
                llm_client.LLMClient = lambda *a, **k: llm
            out.append({"id": c["id"], "segundos": segundos, "uso": uso, "erro": erro, "nota_agente": nota_ret,
                        "fallback": "FALLBACK" in nota_ret, "locais": [v.name for v in venues], "notas": _notas(notas)})
            print(f"  busca {c['id']}: {len(venues)} locais, {uso['chamadas']} chamadas, "
                  f"{'FALLBACK ' if 'FALLBACK' in nota_ret else ''}({segundos}s){' ERRO ' + erro if erro else ''}", flush=True)
    finally:
        adapter.run_graph, llm_client.LLMClient = original_run, original_cls
    return out


def rodar_grupo(llm: Any, so: Optional[int]) -> Dict[str, List[Dict[str, Any]]]:
    from orchestrator.group_agent import GroupAgent, gerar_pauta, verificar_pauta  # noqa: PLC0415

    destaques = []
    for c in [c for c in ev.ler(ev.ARQ_COM)["itens"] if c.get("entrada")][:so]:
        ids = [str(i["place_id"]) for i in c["entrada"]["search_response"]["items"]]
        com_gente = ids[1] if len(ids) > 1 else None
        m, t0 = Medidor(llm), time.time()
        r = GroupAgent(llm, contar_slots=lambda _ids: {com_gente: 2} if com_gente else {})(dict(c["entrada"]))
        nota = r.get("note", "")
        plano = r["group_plan"]
        destaques.append({"id": c["id"], "segundos": round(time.time() - t0, 2), "uso": m.delta(), "nota_agente": nota,
                          "tentativas": _tentativas(nota), "llm": nota.startswith("grupo llm"),
                          "destacou_slot_com_gente": plano.get("highlight_place_id") == com_gente,
                          "motivo": plano.get("highlight_reason")})
        print(f"  destaque {c['id']}: {nota[:70]}", flush=True)
    pautas = []
    for atv, lugar, gostos in GRUPOS_PAUTA[:so]:
        m, t0 = Medidor(llm), time.time()
        perguntas, origem = gerar_pauta(gostos, atv, lugar, llm=llm, prazo_s=600)
        uso = m.delta()
        pautas.append({"id": atv, "segundos": round(time.time() - t0, 2), "uso": uso, "origem": origem,
                       "tentativas": uso["chamadas"] if origem == "llm" else None, "pauta": perguntas})
        print(f"  pauta {atv}: {origem} em {uso['chamadas']} chamada(s)", flush=True)
    _ = verificar_pauta
    return {"destaque": destaques, "pauta": pautas}


# ------------------------------------------------------------------------------------------- resumo
def _media(v: List[float]) -> Optional[float]:
    v = [x for x in v if x is not None]
    return round(sum(v) / len(v), 3) if v else None


def _medias_notas(linhas: List[Dict[str, Any]]) -> Dict[str, float]:
    por: Dict[str, List[float]] = {}
    for l in linhas:
        for n in l["notas"]:
            if ":" not in n["nome"]:  # notas por local (juiz_local_*:<id>) ficam só no .json
                por.setdefault(n["nome"], []).append(n["valor"])
    return {k: _media(v) for k, v in sorted(por.items())}


def resumir(r: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    seg = lambda ls: _media([l["segundos"] for l in ls])  # noqa: E731
    tok = lambda ls, k: _media([l["uso"][k] for l in ls])  # noqa: E731
    if "nlu" in r:
        ls = r["nlu"]
        out["nlu"] = {"n": len(ls), "erros": sum(1 for l in ls if l["erro"]), "segundos": seg(ls),
                      "tokens_in": tok(ls, "prompt_tokens"), "tokens_out": tok(ls, "completion_tokens"),
                      **_medias_notas(ls)}
    if "comunicacao" in r:
        ls = r["comunicacao"]
        # Caiu no formatador = o texto é do código, não do modelo: a qualidade é medida só nas saídas do LLM.
        do_llm = [l for l in ls if l["tentativas"] is not None]
        out["comunicacao"] = {"n": len(ls), "llm_1a_tentativa": _media([1.0 if l["tentativas"] == 1 else 0.0 for l in ls]),
                              "caiu_no_formatador": len(ls) - len(do_llm),
                              "motivos_reprovacao": sorted({re.sub(r" de .*| \d.*", "", l["nota_agente"].split("reprovado: ")[-1])
                                                            for l in ls if "reprovado" in l["nota_agente"]}),
                              "segundos": seg(ls), "tokens_in": tok(ls, "prompt_tokens"),
                              "tokens_out": tok(ls, "completion_tokens"), "n_do_llm": len(do_llm), **_medias_notas(do_llm)}
    if "busca" in r:
        ls = r["busca"]
        out["busca"] = {"n": len(ls), "fallback": sum(1 for l in ls if l["fallback"]),
                        "erros": sum(1 for l in ls if l["erro"]), "sem_locais": sum(1 for l in ls if not l["locais"]),
                        "chamadas": _media([l["uso"]["chamadas"] for l in ls]), "segundos": seg(ls),
                        "tokens_in": tok(ls, "prompt_tokens"), "tokens_out": tok(ls, "completion_tokens"),
                        **_medias_notas([l for l in ls if not l["fallback"]])}
    if "grupo" in r:
        d, p = r["grupo"]["destaque"], r["grupo"]["pauta"]
        out["grupo"] = {
            "destaque_n": len(d), "destaque_llm_1a_tentativa": _media([1.0 if l["tentativas"] == 1 else 0.0 for l in d]),
            "destaque_caiu_no_fallback": sum(1 for l in d if not l["llm"]),
            "destaque_slot_com_gente": _media([1.0 if l["destacou_slot_com_gente"] else 0.0 for l in d]),
            "destaque_segundos": seg(d),
            "pauta_n": len(p), "pauta_llm_1a_tentativa": _media([1.0 if l["tentativas"] == 1 else 0.0 for l in p]),
            "pauta_caiu_no_fallback": sum(1 for l in p if l["origem"] != "llm"), "pauta_segundos": seg(p),
        }
    return out


# ------------------------------------------------------------------------------------------- relatório
LINHAS_MD = [
    ("NLU (30 pedidos do golden)", "nlu", [
        ("Ação certa (recomendar/abster/clarificar)", "nlu_acao_correta"), ("Exatidão dos campos", "nlu_exatidao_campos"),
        ("Categoria núcleo", "nlu_categoria_nucleo"), ("Região", "nlu_regiao"), ("Turno", "nlu_turno"),
        ("Cadeira de rodas", "nlu_cadeira_rodas"), ("Erros (JSON/contrato inválido)", "erros"),
        ("Segundos por pedido", "segundos"), ("Tokens de entrada / saída", "tokens")]),
    ("Communication Agent (17 casos)", "comunicacao", [
        ("Texto do LLM aprovado na 1ª tentativa", "llm_1a_tentativa"), ("Caiu no formatador (sem LLM)", "caiu_no_formatador"),
        ("Casos com texto do LLM (base das notas abaixo)", "n_do_llm"),
        ("Fundamentada (só fatos das evidências)", "com_fundamentada"), ("Avisos obrigatórios", "com_avisos"),
        ("Lugares na ordem", "com_lugares_na_ordem"), ("Concisão", "com_concisao"),
        ("Similaridade com a referência", "com_similaridade_referencia"), ("Juiz: média", "juiz_media"),
        ("Segundos por resposta", "segundos"), ("Tokens de entrada / saída", "tokens")]),
    ("Retrieval Agent com tools (12 pedidos)", "busca", [
        ("Caiu no pipeline determinístico (FALLBACK)", "fallback"), ("Erros", "erros"),
        ("Dentro do raio (sem fallback)", "busca_dentro_do_raio"), ("Juiz: sem violação (sem fallback)", "juiz_sem_violacao"),
        ("Juiz: intenção atendida (sem fallback)", "juiz_intencao"), ("Juiz: média (sem fallback)", "juiz_media"), ("Chamadas ao LLM por busca", "chamadas"),
        ("Segundos por busca", "segundos"), ("Tokens de entrada / saída", "tokens")]),
    ("Group Agent", "grupo", [
        ("Destaque aprovado na 1ª tentativa (17)", "destaque_llm_1a_tentativa"),
        ("Destaque caiu no fallback", "destaque_caiu_no_fallback"),
        ("Destacou o card com gente no slot", "destaque_slot_com_gente"), ("Segundos por destaque", "destaque_segundos"),
        ("Pauta aprovada na 1ª tentativa (8)", "pauta_llm_1a_tentativa"), ("Pauta caiu no fallback", "pauta_caiu_no_fallback"),
        ("Segundos por pauta", "pauta_segundos")]),
]


def _fmt(v: Any) -> str:
    if v is None:
        return "–"
    if isinstance(v, float):
        return f"{v:.0f}" if v >= 100 else f"{v:.2f}"
    return str(v)


def relatorio() -> Path:
    dados = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(SAIDA.glob("*.json"))
             if p.name not in (ARQ_INTENCOES.name, "concorrencia_ollama.json")}
    ordem = sorted(dados, key=lambda k: (not k.startswith("deepseek"), k))
    linhas = ["# DeepSeek x Qwen 2.5 local: comparativo nos agentes do Bubbles", "",
              "Gerado por `scripts/avaliacao/comparar_modelos.py`. Mesmos casos e métricas para todos; o juiz é sempre "
              "o DeepSeek. Qwen via Ollama (Q4_K_M, num_ctx 16384) num Apple M4 com 24 GB. As notas de qualidade do "
              "Communication e da busca contam só as saídas que vieram do modelo (sem as que caíram no fallback).", ""]
    for m in ordem:
        meta = dados[m]["meta"]
        linhas.append(f"- `{m}`: {meta['quando']}, commit `{meta['commit']}`, agentes {', '.join(meta['agentes'])}")
    for titulo, chave, metricas in LINHAS_MD:
        linhas += ["", f"## {titulo}", "", "| métrica | " + " | ".join(f"`{m}`" for m in ordem) + " |",
                   "|---|" + "---:|" * len(ordem)]
        for rotulo, k in metricas:
            cel = []
            for m in ordem:
                s = resumir(dados[m]).get(chave, {})
                cel.append(f"{_fmt(s.get('tokens_in'))} / {_fmt(s.get('tokens_out'))}" if k == "tokens" else _fmt(s.get(k)))
            linhas.append(f"| {rotulo} | " + " | ".join(cel) + " |")
    arq = SAIDA / "comparativo.md"
    arq.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return arq


# ------------------------------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modelos", default="deepseek-flash,qwen2.5:7b,qwen2.5:14b")
    ap.add_argument("--agentes", default="nlu,comunicacao,grupo,busca")
    ap.add_argument("--so", type=int, default=None, help="só os N primeiros casos de cada avaliação")
    ap.add_argument("--relatorio", action="store_true", help="só refaz o comparativo.md")
    args = ap.parse_args()
    if args.relatorio:
        print(relatorio())
        return
    ev.carregar_envs()
    from orchestrator.llm_client import LLMClient  # noqa: PLC0415

    juiz = LLMClient()
    agentes = args.agentes.split(",")
    embed = None
    if "comunicacao" in agentes:
        from orchestrator.retrieval_common import _pipeline  # noqa: PLC0415

        emb = _pipeline()[1]
        modelo_emb = emb.carregar_modelo()
        embed = lambda t: emb.gerar_embedding_consulta(t, modelo_emb)  # noqa: E731
    SAIDA.mkdir(parents=True, exist_ok=True)
    for modelo in args.modelos.split(","):
        print(f"== {modelo}", flush=True)
        llm = cliente(modelo)
        arq = SAIDA / f"{modelo.replace(':', '_')}.json"
        res: Dict[str, Any] = json.loads(arq.read_text(encoding="utf-8")) if arq.is_file() else {}
        res.pop("resumo", None)
        for a in agentes:
            t0 = time.time()
            if a == "nlu":
                res["nlu"] = rodar_nlu(llm, args.so)
            elif a == "comunicacao":
                res["comunicacao"] = rodar_comunicacao(llm, juiz, embed, args.so)
            elif a == "busca":
                res["busca"] = rodar_busca(llm, juiz, args.so)
            elif a == "grupo":
                res["grupo"] = rodar_grupo(llm, args.so)
            print(f"-- {modelo} {a}: {round(time.time() - t0)}s", flush=True)
            feitos = sorted(k for k in res if k in ("nlu", "comunicacao", "busca", "grupo"))
            res["meta"] = {"modelo": modelo, "commit": ev.commit_atual(), "agentes": feitos, "so": args.so,
                           "quando": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            res["resumo"] = resumir(res)
            arq.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        print(json.dumps(res["resumo"], ensure_ascii=False, indent=1), flush=True)
    print(relatorio())


if __name__ == "__main__":
    main()
