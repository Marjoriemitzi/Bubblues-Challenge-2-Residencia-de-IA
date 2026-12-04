"""Evals das respostas da LLM (NLU e Communication) contra o golden dataset em docs/avaliacao/golden/.

Os avaliadores sao funcoes puras: recebem o caso do golden e a saida obtida e devolvem uma lista de `Nota`.
O runner (`scripts/avaliacao/eval_llm.py`) roda o agente real, aplica os avaliadores e publica no Langfuse.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class Nota:
    """Um score de um avaliador: `valor` em [0, 1] (ou contagem, quando o nome diz), com o motivo."""

    nome: str
    valor: float
    comentario: str = ""


def media(valores: list) -> Optional[float]:
    v = [x for x in valores if x is not None]
    return sum(v) / len(v) if v else None
