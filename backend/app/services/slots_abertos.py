"""Slots de Pareamento em formação com vaga: o sinal que a busca usa para favorecer quem já tem gente.

Um Membro que pede "café sábado à tarde" tem mais chance de formar grupo se cair num slot que já tem
pessoas (mesmo local, dia e turno, ADR-0003). A busca consulta aqui, para os locais que ela já achou
dentro do raio do Membro, quantas pessoas estão em cada slot aberto compatível.

Só contagens: quem está no slot nunca sai daqui.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Optional, Protocol, Sequence, Tuple

from ..db import get_connection

# Bonus de ordenacao (nao entra no score) PEQUENO de proposito: o slot aberto so passa na frente de um
# local cujo score seja no maximo `bonus` maior (quase empate). Um local claramente mais aderente nunca
# perde a vez por causa de um grupo em formacao; entre parecidos, ganha o que ja tem gente.
BONUS_BASE = 0.02
BONUS_POR_MEMBRO = 0.005
BONUS_MAXIMO = 0.035


def bonus_slot_aberto(membros: int) -> float:
    """Bonus de ordenacao para um local com slot aberto que ja tem `membros` pessoas (0 = sem slot)."""
    if membros <= 0:
        return 0.0
    return round(min(BONUS_MAXIMO, BONUS_BASE + BONUS_POR_MEMBRO * membros), 4)


class SlotsAbertos(Protocol):
    def contar(self, place_ids: Sequence[str], turno: str, inicio: datetime,
               agora: Optional[datetime] = None) -> Dict[str, int]:
        """{place_id: pessoas no slot} dos slots em formação, com vaga, desse dia e turno."""
        ...


class PostgresSlotsAbertos:
    """Lê `pairing_slots` + `slot_members` com as mesmas regras de `join_slot` para aceitar alguém.

    Slot aceita quem chega se está `em_formacao`, o check-in ainda não abriu e tem vaga (< max_members).
    Slot vazio (todos desistiram) não conta.
    """

    def contar(self, place_ids: Sequence[str], turno: str, inicio: datetime,
               agora: Optional[datetime] = None) -> Dict[str, int]:
        ids = sorted({str(p) for p in place_ids})
        if not ids:
            return {}
        with get_connection(autocommit=True, dict_cursor=True) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT ps.place_id, MAX(n.membros) AS membros
                    FROM pairing_slots ps
                    CROSS JOIN LATERAL (
                        SELECT COUNT(*) AS membros FROM slot_members sm
                        WHERE sm.slot_id = ps.slot_id AND sm.participation_status != 'desistencia_previa'
                    ) n
                    WHERE ps.place_id = ANY(%s) AND ps.turno = %s AND ps.scheduled_at = %s
                      AND ps.status = 'em_formacao' AND ps.checkin_opens_at > %s
                      AND n.membros > 0 AND n.membros < ps.max_members
                    GROUP BY ps.place_id
                    """,
                    (ids, turno, inicio, agora or datetime.now(timezone.utc)),
                )
                return {str(r["place_id"]): int(r["membros"]) for r in cur.fetchall()}


class MemoriaSlotsAbertos:
    """Para testes e para a avaliação offline (simula Membros entrando, sem gravar no banco)."""

    def __init__(self, max_membros: int = 8) -> None:
        self.max_membros = max_membros
        self.slots: Dict[Tuple[str, str, datetime], int] = {}

    def entrar(self, place_id: str, turno: str, inicio: datetime) -> int:
        chave = (str(place_id), turno, inicio)
        self.slots[chave] = self.slots.get(chave, 0) + 1
        return self.slots[chave]

    def contar(self, place_ids: Sequence[str], turno: str, inicio: datetime,
               agora: Optional[datetime] = None) -> Dict[str, int]:
        out = {}
        for pid in {str(p) for p in place_ids}:
            n = self.slots.get((pid, turno, inicio), 0)
            if 0 < n < self.max_membros:
                out[pid] = n
        return out


class SemSlotsAbertos:
    """Desliga o sinal (BUSCA_FAVORECER_SLOT_ABERTO=false): a busca fica como antes."""

    def contar(self, place_ids: Sequence[str], turno: str, inicio: datetime,
               agora: Optional[datetime] = None) -> Dict[str, int]:
        return {}
