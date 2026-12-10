"""Avaliadores do NLU: o `structured_request` obtido contra o esperado do golden, campo a campo.

No golden, um campo ausente em `esperado` nao e cobrado; listas sao os valores aceitos (None = nulo).
Todos em codigo, sem LLM: o NLU devolve um contrato estruturado, entao a comparacao e exata.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional

from . import Nota, media

CAMPOS = ("regiao", "raio_km", "ruido", "turno", "cadeira_rodas", "idoso", "pet")


def _norm(t: Any) -> str:
    s = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def acao_obtida(req: Optional[Dict[str, Any]]) -> str:
    if req is None:
        return "falhou"
    if not req.get("intent_valid", True):
        return "abster"
    return "clarificar" if req.get("clarification_needed") else "recomendar"


def _valor(req: Dict[str, Any], campo: str) -> Any:
    esp = req.get("spatial_constraints") or {}
    tmp = req.get("temporal_constraints") or {}
    ace = req.get("accessibility_requirements") or {}
    return {
        "regiao": esp.get("target_region"),
        "raio_km": esp.get("max_radius_km"),
        "ruido": req.get("noise_tolerance"),
        "turno": tmp.get("preferred_time_slot"),
        "cadeira_rodas": bool(ace.get("wheelchair_required")),
        "idoso": bool(ace.get("elder_friendly")),
        "pet": bool(ace.get("pet_friendly")),
    }[campo]


def _confere(campo: str, esperado: Any, obtido: Any) -> bool:
    if campo == "regiao":
        if esperado is None:
            return obtido in (None, "")
        return _norm(obtido) in {_norm(x) for x in esperado}
    if campo == "raio_km":
        return obtido is not None and abs(float(obtido) - float(esperado)) <= 0.01
    if isinstance(esperado, list):
        return obtido in esperado
    return obtido == esperado


def avaliar(caso: Dict[str, Any], req: Optional[Dict[str, Any]]) -> List[Nota]:
    """Scores de um caso. `req` e o structured_request obtido (None se o NLU falhou)."""
    esperado = caso["esperado"]
    acao = acao_obtida(req)
    notas = [
        Nota("nlu_valido", 0.0 if req is None else 1.0),
        Nota("nlu_acao_correta", 1.0 if acao == esperado["acao"] else 0.0, f"esperado={esperado['acao']} obtido={acao}"),
    ]
    # Os campos so fazem sentido quando o caso e uma busca e o NLU tambem decidiu buscar.
    if req is None or esperado["acao"] != "recomendar" or acao != "recomendar":
        return notas

    previstas = list(req.get("target_amenities") or [])
    nucleo, aceitas = set(esperado["categorias_nucleo"]), set(esperado["categorias_aceitas"])
    fora = [c for c in previstas if c not in aceitas]
    notas.append(Nota("nlu_categoria_nucleo", 1.0 if nucleo & set(previstas) else 0.0,
                      f"previstas={previstas} nucleo={sorted(nucleo)}"))
    notas.append(Nota("nlu_categorias_precisao", (len(previstas) - len(fora)) / len(previstas) if previstas else 0.0,
                      f"fora do aceito: {fora}" if fora else "todas aceitas"))

    acertos = []
    for campo in CAMPOS:
        if campo not in esperado:
            continue
        obtido = _valor(req, campo)
        ok = _confere(campo, esperado[campo], obtido)
        acertos.append(1.0 if ok else 0.0)
        notas.append(Nota(f"nlu_{campo}", 1.0 if ok else 0.0, f"esperado={esperado[campo]!r} obtido={obtido!r}"))
    notas.append(Nota("nlu_exatidao_campos", media(acertos) or 0.0, f"{int(sum(acertos))}/{len(acertos)} campos"))
    return notas
