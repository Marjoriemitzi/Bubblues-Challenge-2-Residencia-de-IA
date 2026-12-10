"""Regiões do DF aceitas no Perfil Base e no pedido.

A lista sugerida nas telas são as 35 Regiões Administrativas oficiais (nomes iguais aos da tabela `regioes`,
admin_level=8 do OSM) mais os bairros do Plano Piloto que os Membros mais citam. Fora da lista, um nome
digitado é aceito se existir na tabela `regioes` (bairros, quadras e setores do DF vindos do OSM).

As mesmas listas ficam em `frontend/src/data/regioes.ts` e `mobile/src/data/regioes.ts`; o teste
`test_regions.py` garante que as três continuam iguais.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from typing import Callable, Dict, Optional, Tuple

logger = logging.getLogger("bubbles.regions")

REGIOES_ADMINISTRATIVAS: Tuple[str, ...] = (
    "Água Quente", "Águas Claras", "Arapoanga", "Arniqueira", "Brazlândia", "Candangolândia", "Ceilândia",
    "Cruzeiro", "Fercal", "Gama", "Guará", "Itapoã", "Jardim Botânico", "Lago Norte", "Lago Sul",
    "Núcleo Bandeirante", "Paranoá", "Park Way", "Planaltina", "Plano Piloto", "Recanto das Emas",
    "Riacho Fundo", "Riacho Fundo II", "Samambaia", "Santa Maria", "São Sebastião", "SCIA", "SIA",
    "Sobradinho", "Sobradinho II", "Sol Nascente/Pôr do Sol", "Sudoeste e Octogonal", "Taguatinga",
    "Varjão", "Vicente Pires",
)
BAIRROS_PLANO_PILOTO: Tuple[str, ...] = ("Asa Sul", "Asa Norte", "Setor Noroeste", "Vila Planalto")
REGIOES_SUGERIDAS: Tuple[str, ...] = BAIRROS_PLANO_PILOTO + REGIOES_ADMINISTRATIVAS


def normalizar(texto: str) -> str:
    """Minúsculas, sem acento, só letras/números separados por um espaço (igual ao `regioes.nome_normalizado`)."""
    sem_acento = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", sem_acento.lower()).strip()


_SUGERIDAS_POR_CHAVE: Dict[str, str] = {normalizar(r): r for r in REGIOES_SUGERIDAS}
# Grafias comuns que não batem com o nome oficial.
_APELIDOS: Dict[str, str] = {
    "brasilia": "Plano Piloto",
    "sudoeste": "Sudoeste e Octogonal",
    "octogonal": "Sudoeste e Octogonal",
    "noroeste": "Setor Noroeste",
    "estrutural": "SCIA",
    "sol nascente": "Sol Nascente/Pôr do Sol",
    "por do sol": "Sol Nascente/Pôr do Sol",
}

RegionLookup = Callable[[str], Optional[str]]


def _buscar_no_banco(chave: str) -> Optional[str]:
    """Nome oficial de uma região do OSM com o mesmo nome normalizado, ou None."""
    from .db import get_connection  # noqa: PLC0415

    with get_connection(autocommit=True, dict_cursor=False) as conn:
        linha = conn.execute(
            "SELECT nome FROM regioes WHERE nome_normalizado = %s ORDER BY prioridade, osm_type, osm_id LIMIT 1",
            (chave,),
        ).fetchone()
    return linha[0] if linha else None


def canonical_region(nome: Optional[str], lookup: Optional[RegionLookup] = _buscar_no_banco) -> Optional[str]:
    """Devolve o nome canônico da região ou None se ela não existe no DF.

    Ordem: lista sugerida e apelidos (sem banco) e depois a tabela `regioes`. Sem banco, só a lista vale.
    """
    chave = normalizar(nome or "")
    if not chave:
        return None
    if chave in _SUGERIDAS_POR_CHAVE:
        return _SUGERIDAS_POR_CHAVE[chave]
    if chave in _APELIDOS:
        return _APELIDOS[chave]
    if lookup is None:
        return None
    try:
        return lookup(chave)
    except Exception as exc:  # banco fora do ar: não derruba o perfil, só recusa o nome desconhecido
        logger.warning("Consulta de região indisponível (%s); aceitando só a lista do DF.", type(exc).__name__)
        return None


def find_region_in_text(texto: str) -> Optional[str]:
    """Primeira região da lista citada em um texto livre (vence o nome mais longo: 'Riacho Fundo II')."""
    alvo = f" {normalizar(texto or '')} "
    candidatos = list(_SUGERIDAS_POR_CHAVE.items()) + list(_APELIDOS.items())
    for chave, nome in sorted(candidatos, key=lambda kv: len(kv[0]), reverse=True):
        if f" {chave} " in alvo:
            return nome
    return None


def get_region_lookup() -> Optional[RegionLookup]:
    """Dependência FastAPI: consulta à tabela `regioes` (os testes trocam por um dicionário)."""
    return _buscar_no_banco
