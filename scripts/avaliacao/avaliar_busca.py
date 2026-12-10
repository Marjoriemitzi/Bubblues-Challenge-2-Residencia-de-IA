#!/usr/bin/env python3
"""Avaliacao offline da busca, pelo mesmo caminho da API (DiscoveryService: NLU -> grafo -> VerifiedVenue).

Nao roda a cada pedido: e para teste e para comparar versoes.

Subcomandos:
  juiz          LLM-as-a-judge: para cada caso de docs/avaliacao/busca/casos_juiz_v1.json, interpreta o pedido,
                busca os 3 locais e avalia (codigo + juiz) a aderencia ao pedido e ao Perfil Base.
  convergencia  para cada grupo de docs/avaliacao/busca/grupos_convergencia_v1.json (mesmo desejo escrito de
                jeitos diferentes), roda cada frase N vezes e mede se os Membros cairiam no mesmo Slot de
                Pareamento (local + dia + turno), com a chance de formar grupo (quorum 3).
                Com --sequencial, os Membros chegam um por vez e entram no slot do card escolhido; o proximo
                ja ve esses slots (sinal de slot aberto). --sem-slot-aberto desliga o sinal (linha de base).

  python scripts/avaliacao/avaliar_busca.py juiz [--so J-01,J-04] [--juiz-modelo deepseek-chat]
  python scripts/avaliacao/avaliar_busca.py convergencia [--so G-01] [--rodadas 2] [--modo llm|deterministic]
  python scripts/avaliacao/avaliar_busca.py convergencia --sequencial [--sem-slot-aberto] [--simulacoes 20]

Saidas: docs/avaliacao/busca/resultados/<alvo>_<modo>_<commit>.json e <alvo>_<modo>_ultimo.md.
Precisa de DEEPSEEK_API_KEY e do catalogo no PostgreSQL (DB_*). Os pedidos sao sinteticos: nenhum dado de
Membro real e lido ou gravado (RNF02).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "data-pipeline"))

PASTA = RAIZ / "docs" / "avaliacao" / "busca"
RESULTADOS = PASTA / "resultados"
ARQ_JUIZ = PASTA / "casos_juiz_v1.json"
ARQ_GRUPOS = PASTA / "grupos_convergencia_v1.json"


def carregar_envs() -> None:
    try:
        from dotenv import load_dotenv  # noqa: PLC0415
    except ImportError:
        return
    for pasta in [Path.cwd(), RAIZ, RAIZ / "data-pipeline"]:
        if (pasta / ".env").is_file():
            load_dotenv(pasta / ".env")


def commit_atual() -> str:
    if os.getenv("EVAL_COMMIT"):
        return os.environ["EVAL_COMMIT"]
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
        sujo = subprocess.run(["git", "status", "--porcelain", "--", "orchestrator", "backend"], cwd=RAIZ,
                              capture_output=True, text=True).stdout.strip()
    except FileNotFoundError:
        return "sem-git"
    return (sha or "sem-git") + ("+local" if sujo else "")


def gravar(arq: Path, dados: Any) -> None:
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(dados, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ execucao (mesmo caminho da API)
def executar(servico: Any, texto: str, perfil: Dict[str, Any], intent: Any = None) -> Dict[str, Any]:
    from backend.app.schemas.member import MemberProfileSchema  # noqa: PLC0415
    from backend.app.services.meeting_service import horario_do_slot  # noqa: PLC0415

    profile = MemberProfileSchema.model_validate({"name": "Membro Avaliacao", **perfil})
    inicio = time.monotonic()
    erro = None
    intent, venues = None, []
    try:
        intent = intent or servico.interpret_intent(texto, profile)  # reusar: compara so a busca
        venues = servico.recommend(intent)
    except Exception as exc:  # o eval registra a falha e segue
        erro = f"{type(exc).__name__}: {str(exc)[:200]}"
    agora = datetime.now(timezone.utc)
    cards = []
    for v in venues:
        turno, quando = horario_do_slot(v, agora)
        cards.append({"slot": f"{v.place_id}|{quando.date().isoformat()}|{turno}", "placeId": v.place_id,
                      "nome": v.name, "venue": v.model_dump(by_alias=True)})
    return {
        "texto": texto,
        "perfil": profile.model_dump(by_alias=True),
        "intencao": intent.model_dump(by_alias=True) if intent else {},
        "cards": cards,
        "segundos": round(time.monotonic() - inicio, 1),
        "erro": erro,
    }


def _servico(modo: str, slots_abertos: Any = None) -> Any:
    os.environ["RETRIEVAL_MODE"] = modo
    from backend.app.config import get_settings  # noqa: PLC0415

    get_settings.cache_clear()
    from backend.app.services.orchestrator_adapter import DiscoveryService  # noqa: PLC0415
    from backend.app.services.slots_abertos import SemSlotsAbertos  # noqa: PLC0415

    # A avaliacao nunca le nem grava slots reais: sem simulacao, o sinal fica desligado.
    return DiscoveryService(slots_abertos=slots_abertos or SemSlotsAbertos())


# ------------------------------------------------------------------ juiz
def cmd_juiz(args: argparse.Namespace) -> None:
    from orchestrator.evals.busca import avaliar_codigo, julgar, resumo  # noqa: PLC0415
    from orchestrator.llm_client import LLMClient  # noqa: PLC0415

    casos = json.loads(ARQ_JUIZ.read_text(encoding="utf-8"))["casos"]
    if args.so:
        casos = [c for c in casos if c["id"] in set(args.so.split(","))]
    servico = _servico(args.modo)
    juiz = LLMClient(model=args.juiz_modelo) if args.juiz_modelo else LLMClient()
    if args.slots_vizinhos:
        return cmd_juiz_slots(args, casos, servico, juiz)

    def um(caso: Dict[str, Any]) -> Dict[str, Any]:
        ex = executar(servico, caso["pedido"], caso["perfil"])
        locais = [c["venue"] for c in ex["cards"]]
        notas = avaliar_codigo(ex["perfil"], ex["intencao"], locais) + julgar(
            juiz, ex["perfil"], caso["pedido"], ex["intencao"], locais)
        print(f"  {caso['id']}: {len(locais)} locais em {ex['segundos']}s"
              + (f" | erro {ex['erro']}" if ex["erro"] else ""), flush=True)
        return {"id": caso["id"], **ex, "notas": [n.__dict__ for n in notas]}

    with ThreadPoolExecutor(max_workers=args.paralelo) as pool:
        resultados = list(pool.map(um, casos))

    from orchestrator.evals import Nota  # noqa: PLC0415

    por_caso = {r["id"]: [Nota(**n) for n in r["notas"]] for r in resultados}
    saida = {
        "alvo": "juiz", "modo": args.modo, "commit": commit_atual(),
        "juiz_modelo": getattr(juiz, "model", None), "quando": datetime.now(timezone.utc).isoformat(),
        "resumo": resumo(por_caso), "casos": resultados,
    }
    _salvar("juiz", args.modo, saida, _md_juiz(saida))


def cmd_juiz_slots(args: argparse.Namespace, casos: List[Dict[str, Any]], servico: Any, juiz: Any) -> None:
    """Comparacao pareada: o sinal de slot aberto deturpa a busca?

    Para cada caso: busca sem slots ("sem"); poe 2 pessoas em slots dos locais 4 a 6 da mesma busca (os logo
    abaixo do top-3, os que o bonus poderia subir); busca de novo com o sinal ("com"), com a MESMA intencao.
    As duas listas passam pelas mesmas notas de codigo e pelo mesmo juiz.
    """
    from backend.app.schemas.discovery import InterpretedIntentSchema  # noqa: PLC0415
    from backend.app.services.meeting_service import horario_do_slot  # noqa: PLC0415
    from backend.app.services.slots_abertos import MemoriaSlotsAbertos  # noqa: PLC0415
    from orchestrator.evals import Nota  # noqa: PLC0415
    from orchestrator.evals.busca import avaliar_codigo, julgar, resumo  # noqa: PLC0415

    def notas(ex: Dict[str, Any], pedido: str) -> List[Dict[str, Any]]:
        locais = [c["venue"] for c in ex["cards"]]
        ns = avaliar_codigo(ex["perfil"], ex["intencao"], locais) + julgar(juiz, ex["perfil"], pedido, ex["intencao"], locais)
        return [n.__dict__ for n in ns]

    def um(caso: Dict[str, Any]) -> Dict[str, Any]:
        sem = executar(servico, caso["pedido"], caso["perfil"])
        mem, vizinhos = MemoriaSlotsAbertos(), []
        if sem["intencao"] and sem["cards"]:
            intent = InterpretedIntentSchema.model_validate(sem["intencao"])
            agora = datetime.now(timezone.utc)
            try:
                vizinhos = servico.recommend(intent, page_offset=1)
            except Exception:  # noqa: BLE001
                vizinhos = []
            for v in vizinhos:
                turno, inicio = horario_do_slot(v, agora)
                mem.entrar(v.place_id, turno, inicio)
                mem.entrar(v.place_id, turno, inicio)
            com = executar(_servico(args.modo, mem), caso["pedido"], caso["perfil"], intent=intent)
        else:
            com = sem
        ids_sem, ids_com = [c["placeId"] for c in sem["cards"]], [c["placeId"] for c in com["cards"]]
        print(f"  {caso['id']}: sem {ids_sem} | com {ids_com} | slots em {[v.place_id for v in vizinhos]}", flush=True)
        return {"id": caso["id"], "texto": caso["pedido"], "intencao": sem["intencao"],
                "slots_em": [v.place_id for v in vizinhos],
                "sem": {"cards": [{k: c[k] for k in ("placeId", "nome")} | {"km": c["venue"]["distanceKm"]} for c in sem["cards"]],
                        "notas": notas(sem, caso["pedido"]), "erro": sem["erro"]},
                "com": {"cards": [{k: c[k] for k in ("placeId", "nome")} | {"km": c["venue"]["distanceKm"],
                                   "pessoas": c["venue"].get("openSlotMembers")} for c in com["cards"]],
                        "notas": notas(com, caso["pedido"]) if com is not sem else notas(sem, caso["pedido"]),
                        "erro": com["erro"]},
                "mesma_lista": ids_sem == ids_com, "mesmo_conjunto": set(ids_sem) == set(ids_com)}

    with ThreadPoolExecutor(max_workers=args.paralelo) as pool:
        res = list(pool.map(um, casos))
    resumos = {lado: resumo({r["id"]: [Nota(**n) for n in r[lado]["notas"]] for r in res}) for lado in ("sem", "com")}
    saida = {"alvo": "juiz_slots_vizinhos", "modo": args.modo, "commit": commit_atual(),
             "juiz_modelo": getattr(juiz, "model", None), "quando": datetime.now(timezone.utc).isoformat(),
             "resumo": resumos, "mesma_lista": sum(r["mesma_lista"] for r in res),
             "mesmo_conjunto": sum(r["mesmo_conjunto"] for r in res), "casos": res}
    linhas = [f"# Juiz com e sem slots abertos vizinhos ({args.modo}, {saida['commit']})", "",
              f"Juiz: `{saida['juiz_modelo']}` · {saida['quando'][:16]} UTC · {len(res)} casos · mesma lista "
              f"{saida['mesma_lista']}/{len(res)} · mesmo conjunto {saida['mesmo_conjunto']}/{len(res)}", "",
              "| Nota | Sem slots | Com slots nos locais 4 a 6 |", "|---|---|---|"]
    for k in resumos["sem"]:
        linhas.append(f"| `{k}` | {resumos['sem'][k]:.2f} | {resumos['com'].get(k, float('nan')):.2f} |")
    linhas += ["", "## Por caso", ""]
    for r in res:
        fmt = lambda cs: ", ".join(f"{c['nome']} ({c['km']} km" + (f", {c['pessoas']} no slot" if c.get("pessoas") else "") + ")" for c in cs) or "nenhum"  # noqa: E731
        media = lambda lado: next((n["valor"] for n in r[lado]["notas"] if n["nome"] == "juiz_media"), None)  # noqa: E731
        linhas += [f"### {r['id']}: {r['texto']}", "", f"- Sem: {fmt(r['sem']['cards'])} · juiz {media('sem')}",
                   f"- Com: {fmt(r['com']['cards'])} · juiz {media('com')}", ""]
    _salvar("juiz_slots_vizinhos", args.modo, saida, "\n".join(linhas))


def _md_juiz(s: Dict[str, Any]) -> str:
    linhas = [f"# LLM-as-a-judge da busca ({s['modo']}, {s['commit']})", "",
              f"Juiz: `{s['juiz_modelo']}` · {s['quando'][:16]} UTC · {len(s['casos'])} casos", "",
              "| Nota | Média |", "|---|---|"]
    linhas += [f"| `{k}` | {v:.2f} |" for k, v in s["resumo"].items()]
    linhas += ["", "## Por caso", ""]
    for c in s["casos"]:
        n = {x["nome"]: x for x in c["notas"]}
        locais = ", ".join(f"{card['nome']} ({card['venue']['distanceKm']} km)" for card in c["cards"]) or "nenhum"
        linhas += [f"### {c['id']}: {c['texto']}", "",
                   f"- Perfil: {c['perfil']['region']}, {c['perfil']['maxRadiusKm']:g} km, ruído {c['perfil']['noiseTolerance']}"
                   + (", cadeira de rodas" if c['perfil']['wheelchairRequired'] else ""),
                   f"- Interpretação: {c['intencao'].get('activity')} · {c['intencao'].get('when')} · {c['intencao'].get('region')}",
                   f"- Locais: {locais}"]
        for nome in ("juiz_media", "juiz_pedido", "juiz_perfil", "juiz_intencao", "juiz_conjunto", "juiz_sem_violacao",
                     "busca_dentro_do_raio", "busca_acessibilidade_exigida", "juiz_falhou"):
            if nome in n:
                coment = f" — {n[nome]['comentario']}" if n[nome]["comentario"] else ""
                linhas.append(f"- `{nome}`: {n[nome]['valor']:.2f}{coment}")
        if c.get("erro"):
            linhas.append(f"- erro: {c['erro']}")
        linhas.append("")
    return "\n".join(linhas)


# ------------------------------------------------------------------ convergencia
def _frases(g: Dict[str, Any]) -> List[tuple]:
    out = []
    for f in g["frases"]:
        texto, regiao = (f["texto"], f.get("regiao")) if isinstance(f, dict) else (f, None)
        out.append((texto, {**g["perfil"], **({"region": regiao} if regiao else {})}))
    return out


def cmd_sequencial(args: argparse.Namespace, grupos: List[Dict[str, Any]]) -> None:
    """Membros chegando um por vez: cada um busca, escolhe um card e entra no slot dele (em memoria).

    Com o sinal ligado, a busca de quem chega depois ve os slots abertos; com --sem-slot-aberto, nao.
    Mede a chance de algum slot juntar o quorum (3) e, para a aderencia, quanto o 1o card mudou em relacao
    a busca sem nenhum slot (mesmo local? quantos km a mais? score da formula menor?).
    """
    import random  # noqa: PLC0415
    import threading  # noqa: PLC0415

    from backend.app.services.meeting_service import horario_do_slot  # noqa: PLC0415
    from backend.app.services.slots_abertos import MemoriaSlotsAbertos, SemSlotsAbertos  # noqa: PLC0415

    cache: Dict[tuple, Dict[str, Any]] = {}
    trava = threading.Lock()

    def buscar(texto: str, perfil: Dict[str, Any], mem: Any) -> Dict[str, Any]:
        estado = frozenset(mem.slots.items()) if not args.sem_slot_aberto else frozenset()
        chave = (texto, json.dumps(perfil, sort_keys=True), estado)
        if chave not in cache:
            provedor = SemSlotsAbertos() if args.sem_slot_aberto else mem
            ex = executar(_servico(args.modo, provedor), texto, perfil)
            with trava:
                cache[chave] = ex
        return cache[chave]

    def simular(g: Dict[str, Any], semente: int, escolha: str) -> Dict[str, Any]:
        rng = random.Random(semente)
        mem = MemoriaSlotsAbertos()
        frases = _frases(g)
        top1 = []
        for _ in range(args.membros):
            texto, perfil = rng.choice(frases)
            ex = buscar(texto, perfil, mem)
            if not ex["cards"]:
                continue
            base = buscar(texto, perfil, MemoriaSlotsAbertos())  # mesma busca sem nenhum slot
            # Ao acaso entre os cards, sem depender da ordem (a ordem e o que o sinal muda; aqui conta o conjunto)
            card = ex["cards"][0] if escolha == "top1" else rng.choice(sorted(ex["cards"], key=lambda c: c["placeId"]))
            v = card["venue"]
            from backend.app.schemas.discovery import VerifiedVenueSchema  # noqa: PLC0415

            turno, inicio = horario_do_slot(VerifiedVenueSchema.model_validate(v), datetime.now(timezone.utc))
            mem.entrar(card["placeId"], turno, inicio)
            b0, e0 = base["cards"][0]["venue"], ex["cards"][0]["venue"]
            top1.append({"igual": b0["placeId"] == e0["placeId"],
                         "km_a_mais": round(e0["distanceKm"] - b0["distanceKm"], 2),
                         "score_a_menos": round(b0["scoreDecomposition"]["total"] - e0["scoreDecomposition"]["total"], 4),
                         "mostrou_contagem": any(c["venue"].get("openSlotMembers") for c in ex["cards"])})
        maior = max(mem.slots.values()) if mem.slots else 0
        return {"grupo_formado": maior >= 3, "maior_slot": maior, "top1": top1}

    por_grupo = {}
    for g in grupos:
        res = {}
        for escolha in ("top1", "acaso"):
            sementes = [zlib.crc32(f"{g['id']}|{i}".encode()) for i in range(args.simulacoes)]
            with ThreadPoolExecutor(max_workers=args.paralelo) as pool:
                sims = list(pool.map(lambda sm: simular(g, sm, escolha), sementes))
            t1 = [t for s_ in sims for t in s_["top1"]]
            res[escolha] = {
                "chance_grupo": round(sum(s_["grupo_formado"] for s_ in sims) / len(sims), 4),
                "maior_slot_medio": round(sum(s_["maior_slot"] for s_ in sims) / len(sims), 2),
                "top1_igual_sem_slot": round(sum(t["igual"] for t in t1) / len(t1), 4) if t1 else None,
                "km_a_mais_medio": round(sum(t["km_a_mais"] for t in t1) / len(t1), 3) if t1 else None,
                "km_a_mais_max": max((t["km_a_mais"] for t in t1), default=None),
                "score_a_menos_max": max((t["score_a_menos"] for t in t1), default=None),
                "cards_com_contagem": round(sum(t["mostrou_contagem"] for t in t1) / len(t1), 4) if t1 else None,
            }
        por_grupo[g["id"]] = {"desejo": g["desejo"], **res}
        print(f"  {g['id']}: top1 {res['top1']['chance_grupo']:.0%} · acaso {res['acaso']['chance_grupo']:.0%}", flush=True)

    sinal = "sem_slot" if args.sem_slot_aberto else "com_slot"
    saida = {"alvo": f"sequencial_{sinal}", "modo": args.modo, "commit": commit_atual(), "membros": args.membros,
             "simulacoes": args.simulacoes, "quando": datetime.now(timezone.utc).isoformat(),
             "buscas_distintas": len(cache), "grupos": por_grupo}
    _salvar(f"sequencial_{sinal}", args.modo, saida, _md_sequencial(saida))


def _md_sequencial(s: Dict[str, Any]) -> str:
    linhas = [f"# Pareamento com Membros chegando em sequência ({s['alvo']}, {s['modo']}, {s['commit']})", "",
              f"{s['quando'][:16]} UTC · {s['membros']} Membros por simulação · {s['simulacoes']} simulações · "
              f"{s['buscas_distintas']} buscas distintas", "",
              "| Grupo | Desejo | Grupo de 3 (1º card) | Grupo de 3 (card ao acaso) | 1º card igual ao da busca sem slots "
              "| km a mais (média / máx) | Score da fórmula a menos (máx) |",
              "|---|---|---|---|---|---|---|"]
    for gid, g in s["grupos"].items():
        t, a = g["top1"], g["acaso"]
        linhas.append(f"| {gid} | {g['desejo']} | {_pct(t['chance_grupo'])} | {_pct(a['chance_grupo'])} | "
                      f"{_pct(t['top1_igual_sem_slot'])} | {t['km_a_mais_medio']} / {t['km_a_mais_max']} | "
                      f"{t['score_a_menos_max']} |")
    return "\n".join(linhas)


def cmd_convergencia(args: argparse.Namespace) -> None:
    from orchestrator.evals.convergencia import resumo_grupo  # noqa: PLC0415

    grupos = json.loads(ARQ_GRUPOS.read_text(encoding="utf-8"))["grupos"]
    if args.so:
        grupos = [g for g in grupos if g["id"] in set(args.so.split(","))]
    if args.sequencial:
        return cmd_sequencial(args, grupos)
    servico = _servico(args.modo)

    tarefas = []
    for g in grupos:
        for f in g["frases"]:
            texto, regiao = (f["texto"], f.get("regiao")) if isinstance(f, dict) else (f, None)
            perfil = {**g["perfil"], **({"region": regiao} if regiao else {})}
            for rodada in range(args.rodadas):
                tarefas.append((g["id"], rodada, texto, perfil))

    def uma(t: tuple) -> Dict[str, Any]:
        gid, rodada, texto, perfil = t
        ex = executar(servico, texto, perfil)
        print(f"  {gid} r{rodada}: {[c['nome'] for c in ex['cards']]} ({ex['segundos']}s)"
              + (f" erro {ex['erro']}" if ex["erro"] else ""), flush=True)
        return {"grupo": gid, "rodada": rodada, **ex}

    with ThreadPoolExecutor(max_workers=args.paralelo) as pool:
        execucoes = list(pool.map(uma, tarefas))

    por_grupo = {}
    for g in grupos:
        exs = [e for e in execucoes if e["grupo"] == g["id"]]
        por_grupo[g["id"]] = {"desejo": g["desejo"], **resumo_grupo(exs, membros=args.membros)}
    saida = {
        "alvo": "convergencia", "modo": args.modo, "commit": commit_atual(), "rodadas": args.rodadas,
        "membros_simulados": args.membros, "quando": datetime.now(timezone.utc).isoformat(),
        "grupos": por_grupo,
        "execucoes": [{k: v for k, v in e.items() if k != "perfil"} | {"cards": [
            {kk: vv for kk, vv in c.items() if kk != "venue"} for c in e["cards"]]} for e in execucoes],
    }
    _salvar("convergencia", args.modo, saida, _md_convergencia(saida))


def _pct(v: Optional[float]) -> str:
    return "—" if v is None else f"{v * 100:.0f}%"


def _md_convergencia(s: Dict[str, Any]) -> str:
    m = s["membros_simulados"]
    linhas = [f"# Convergência do pareamento ({s['modo']}, {s['commit']})", "",
              f"{s['quando'][:16]} UTC · {s['rodadas']} rodadas por frase · slot = local + dia + turno", "",
              "| Grupo | Desejo | Mesma frase: top-1 igual | Frases diferentes: algum slot em comum | Par (1º card) | Par (card ao acaso) "
              f"| Grupo de 3 entre {m} (1º card) | Grupo de 3 entre {m} (ao acaso) | Slots distintos |",
              "|---|---|---|---|---|---|---|---|---|"]
    for gid, g in s["grupos"].items():
        c, e = g["convergencia"], g["estabilidade"]
        linhas.append(f"| {gid} | {g['desejo']} | {_pct(e['top1_igual'])} | {_pct(c['algum_slot_em_comum'])} | "
                      f"{_pct(c['chance_par_top1'])} | {_pct(c['chance_par_acaso'])} | {_pct(g[f'chance_grupo_{m}_top1'])} | "
                      f"{_pct(g[f'chance_grupo_{m}_acaso'])} | {g['slots_distintos']} |")
    linhas += ["", "## Concordância da interpretação entre frases diferentes", "",
               "| Grupo | " + " | ".join(next(iter(s["grupos"].values()))["convergencia"]["intencao_campos"]) + " |",
               "|---|" + "---|" * len(next(iter(s["grupos"].values()))["convergencia"]["intencao_campos"])]
    for gid, g in s["grupos"].items():
        linhas.append(f"| {gid} | " + " | ".join(_pct(v) for v in g["convergencia"]["intencao_campos"].values()) + " |")
    linhas += ["", "## Execuções", ""]
    for gid in s["grupos"]:
        linhas.append(f"### {gid}")
        for e in [x for x in s["execucoes"] if x["grupo"] == gid]:
            i = e["intencao"]
            linhas.append(f"- r{e['rodada']} \"{e['texto']}\" → {i.get('targetCategory')} · {i.get('when')} · "
                          f"{i.get('region')} → " + (", ".join(c["nome"] for c in e["cards"]) or "nenhum")
                          + (f" (erro {e['erro']})" if e.get("erro") else ""))
        linhas.append("")
    return "\n".join(linhas)


def _salvar(alvo: str, modo: str, saida: Dict[str, Any], md: str) -> None:
    base = f"{alvo}_{modo}"
    gravar(RESULTADOS / f"{base}_{saida['commit']}.json", saida)
    (RESULTADOS / f"{base}_ultimo.md").write_text(md + "\n", encoding="utf-8")
    print(f"\n{RESULTADOS / f'{base}_ultimo.md'}")
    print(json.dumps(saida.get("resumo") or {k: {kk: (vv["chance_grupo"] if isinstance(vv, dict) and "chance_grupo" in vv else vv)
                                                  for kk, vv in v.items() if kk.startswith("chance") or kk in ("top1", "acaso")}
                                              for k, v in saida.get("grupos", {}).items()}, ensure_ascii=False, indent=1))


def main(argv: Optional[List[str]] = None) -> None:
    carregar_envs()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for nome in ("juiz", "convergencia"):
        sp = sub.add_parser(nome)
        sp.add_argument("--so", help="ids separados por virgula")
        sp.add_argument("--modo", default="llm", choices=("llm", "deterministic"), help="RETRIEVAL_MODE da busca")
        sp.add_argument("--paralelo", type=int, default=4)
        if nome == "juiz":
            sp.add_argument("--juiz-modelo", help="modelo do juiz (padrao: o mesmo do NLU)")
            sp.add_argument("--slots-vizinhos", action="store_true",
                            help="compara a busca sem slots com a busca com slots abertos nos locais 4 a 6")
        else:
            sp.add_argument("--rodadas", type=int, default=2, help="vezes que cada frase roda (mede a estabilidade)")
            sp.add_argument("--membros", type=int, default=5, help="Membros simulados por grupo")
            sp.add_argument("--sequencial", action="store_true",
                            help="Membros chegam um por vez e entram no slot escolhido (mede o sinal de slot aberto)")
            sp.add_argument("--sem-slot-aberto", action="store_true", help="com --sequencial: desliga o sinal")
            sp.add_argument("--simulacoes", type=int, default=20, help="com --sequencial: simulacoes por grupo")
    args = p.parse_args(argv)
    {"juiz": cmd_juiz, "convergencia": cmd_convergencia}[args.cmd](args)


if __name__ == "__main__":
    main()
