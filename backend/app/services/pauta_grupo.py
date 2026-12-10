"""Pauta Quebra-Gelo do grupo: gerada com os gostos de quem está no slot e liberada só 30 min antes do encontro.

- Antes de `liberacao(início)` a API não devolve a pauta (nem pelo `venue`): só quando ela abre.
- Na liberação, o Group_Agent (LLM) escreve 3 perguntas a partir dos gostos do grupo (contagens, nunca quem marcou
  o quê). Sem LLM, ou se ele falhar, entra a pauta padrão com os gostos mais comuns. A pauta é gravada no slot uma
  vez e todos do grupo veem a mesma.
"""

from __future__ import annotations

import logging
from collections import Counter
from datetime import datetime, timedelta
from typing import Callable, Iterable, List, Optional, Sequence, Tuple

from ..config import ensure_repo_paths, get_settings

ensure_repo_paths()

from orchestrator.group_agent import criar_llm_de_grupo, gerar_pauta  # noqa: E402

logger = logging.getLogger("bubbles.pauta")

ANTECEDENCIA = timedelta(minutes=30)

# O que um cliente antigo (que lê `venue.icebreakers`) mostra enquanto a pauta não abre: 3 linhas distintas.
PAUTA_BLOQUEADA: Tuple[str, str, str] = (
    "A Pauta Quebra-Gelo é liberada 30 minutos antes do encontro.",
    "Ela é feita a partir dos gostos em comum das pessoas do grupo.",
    "Volte aqui perto do horário para ver os 3 tópicos.",
)

Gostos = List[Tuple[str, int]]
GeradorPauta = Callable[[Gostos, str, str], List[str]]


def liberacao(inicio: datetime) -> datetime:
    return inicio - ANTECEDENCIA


def liberada(inicio: datetime, agora: datetime) -> bool:
    return agora >= liberacao(inicio)


def gostos_do_grupo(listas: Iterable[Optional[Sequence[str]]]) -> Gostos:
    """[(gosto, quantas pessoas do grupo o marcaram)], do mais comum ao menos (empate: ordem de aparição)."""
    contagem: Counter = Counter()
    nomes, ordem = {}, {}
    for lista in listas:
        for gosto in dict.fromkeys(str(g).strip() for g in (lista or []) if str(g).strip()):
            chave = gosto.casefold()
            nomes.setdefault(chave, gosto)
            ordem.setdefault(chave, len(ordem))
            contagem[chave] += 1
    return [(nomes[k], n) for k, n in sorted(contagem.items(), key=lambda kv: (-kv[1], ordem[kv[0]]))]


def gerar_pauta_do_grupo(gostos: Gostos, atividade: str, lugar: str) -> List[str]:
    """Gerador padrão: Group_Agent com LLM (GROUP_AGENT_MODE; sem chave do DeepSeek, determinístico)."""
    try:
        llm = criar_llm_de_grupo(None if get_settings().has_deepseek_key else "deterministic")
    except Exception as exc:  # noqa: BLE001 - modo inválido ou chave ausente: pauta padrão
        logger.warning("Pauta do grupo sem LLM: %s", type(exc).__name__)
        llm = None
    perguntas, origem = gerar_pauta(gostos, atividade, lugar, llm=llm)
    logger.info("Pauta Quebra-Gelo gerada (%s, %d gostos)", origem, len(gostos))
    return perguntas
