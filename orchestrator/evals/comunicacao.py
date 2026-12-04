"""Avaliadores do Communication: o texto final ao usuario contra os fatos congelados e a resposta de referencia.

Duas camadas:
  1. Codigo (deterministico): fundamentacao (`verificar`, a mesma regra do agente), lugares citados na ordem,
     avisos obrigatorios, concisao, abertura direta e similaridade semantica com a referencia (embeddings).
  2. Juiz LLM (DeepSeek) com rubrica fechada: fidelidade, cobertura, avisos, tom, clareza e comparacao com a
     referencia. O juiz e do mesmo modelo que escreve a resposta (vies de autoavaliacao): por isso as regras
     objetivas ficam no codigo e o juiz so avalia o que codigo nao mede.
"""

from __future__ import annotations

import json
import math
import re
from typing import Any, Callable, Dict, List, Optional, Sequence

from ..communication_agent import _RE_URL, verificar
from . import Nota, media

LIMITE_PALAVRAS = 150
# Aberturas que a regra 6 do prompt proibe (saudacao, introducao, resumo do pedido).
_RE_ABERTURA = re.compile(
    r"^\s*(ol[aá]|oi\b|bom dia|boa tarde|boa noite|aqui est[aã]o|segue|seguem|com base|encontrei|"
    r"claro|que bom|para (o|a|seu|sua) (pedido|busca)|voc[eê] (pediu|procura))",
    re.I,
)
CRITERIOS = ("fidelidade", "cobertura", "avisos", "tom", "clareza")


def separar_resumo(texto: str, resumo: Optional[str]) -> str:
    """O texto escrito pelo modelo, sem o resumo do pedido que o codigo coloca no inicio."""
    t = (texto or "").strip()
    if resumo and t.startswith(resumo):
        t = t[len(resumo):].strip()
    return t


def palavras(texto: str) -> int:
    return len(_RE_URL.sub(" ", texto or "").split())


def avaliar_codigo(fatos: Dict[str, Any], texto_modelo: str, nota_agente: str) -> List[Nota]:
    """Scores deterministicos. `texto_modelo` e o texto sem o resumo do pedido."""
    usou_llm = "comunicacao llm" in (nota_agente or "")
    notas = [Nota("com_usou_llm", 1.0 if usou_llm else 0.0, nota_agente or "")]

    problema = verificar(texto_modelo, fatos)
    notas.append(Nota("com_fundamentada", 0.0 if problema else 1.0, problema or "todos os fatos batem com as evidencias"))

    baixo = texto_modelo.lower()
    posicoes = [baixo.find(l["nome"].lower()) for l in fatos["lugares"]]
    citados = [p for p in posicoes if p >= 0]
    na_ordem = len(citados) == len(posicoes) and citados == sorted(citados)
    notas.append(Nota("com_lugares_na_ordem", 1.0 if na_ordem else 0.0,
                      f"{len(citados)}/{len(posicoes)} citados" + ("" if na_ordem else "; fora de ordem ou faltando")))

    avisos = fatos.get("avisos") or []
    if avisos:
        ok = [a for a in avisos if ("raio" if a["tipo"] == "raio" else "hor") in baixo]
        notas.append(Nota("com_avisos", len(ok) / len(avisos), f"{len(ok)}/{len(avisos)}: {[a['tipo'] for a in avisos]}"))

    n = palavras(texto_modelo)
    notas.append(Nota("com_concisao", 1.0 if n <= LIMITE_PALAVRAS else max(0.0, 1 - (n - LIMITE_PALAVRAS) / LIMITE_PALAVRAS),
                      f"{n} palavras (limite {LIMITE_PALAVRAS}, sem contar links)"))
    abertura = _RE_ABERTURA.match(texto_modelo or "")
    notas.append(Nota("com_abertura_direta", 0.0 if abertura else 1.0,
                      f"abre com '{abertura.group(0).strip()}'" if abertura else "comeca no primeiro lugar"))
    return notas


def cosseno(a: Sequence[float], b: Sequence[float]) -> float:
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0


def similaridade(texto_modelo: str, referencia: str, embed: Callable[[str], Sequence[float]]) -> Nota:
    """Similaridade semantica (cosseno dos embeddings, sem links) entre a resposta e a referencia."""
    limpa = lambda t: _RE_URL.sub(" ", t or "")  # noqa: E731
    v = cosseno(embed(limpa(texto_modelo)), embed(limpa(referencia)))
    return Nota("com_similaridade_referencia", round(max(0.0, v), 4))


# ------------------------------------------------------------------ juiz LLM
SISTEMA_JUIZ = """Voce e um avaliador rigoroso de respostas de um assistente que recomenda espacos publicos do
Distrito Federal. Avalie a RESPOSTA CANDIDATA usando SOMENTE os FATOS fornecidos e a RESPOSTA DE REFERENCIA
(escrita por um humano como exemplo de boa resposta). Nao premie texto longo nem elogioso.

Notas de 1 a 5 para cada criterio:
- fidelidade: so afirma o que esta nos FATOS (nome, distancia, destaques, link). 1 = inventa dados; 5 = tudo verificavel.
- cobertura: cita todos os lugares, na ordem, cada um com distancia, motivo tirado dos destaques e link.
- avisos: incorpora cada aviso obrigatorio com clareza, sem minimizar. Se nao ha avisos, de 5.
- tom: adequado ao perfil ("helena" = calmo, simples, frases curtas; "carla" = objetivo e direto; "neutro" = cordial).
- clareza: facil de entender (inclusive lido em voz alta), sem saudacao/introducao, breve (ate ~150 palavras).
E compare com a referencia: "melhor", "igual" ou "pior" (qualidade geral para o usuario).

Responda SOMENTE com JSON no formato:
{"fidelidade": {"nota": 1-5, "motivo": "..."}, "cobertura": {...}, "avisos": {...}, "tom": {...},
 "clareza": {...}, "comparacao_referencia": {"veredito": "melhor|igual|pior", "motivo": "..."}}"""

_VEREDITO = {"pior": 0.0, "igual": 0.5, "melhor": 1.0}


def mensagens_juiz(fatos: Dict[str, Any], referencia: str, candidata: str) -> List[Dict[str, str]]:
    publico = {k: v for k, v in fatos.items() if not k.startswith("_")}
    corpo = (f"FATOS:\n{json.dumps(publico, ensure_ascii=False, indent=1)}\n\n"
             f"RESPOSTA DE REFERENCIA:\n{referencia}\n\nRESPOSTA CANDIDATA:\n{candidata}")
    return [{"role": "system", "content": SISTEMA_JUIZ}, {"role": "user", "content": corpo}]


def interpretar_juiz(conteudo: str) -> List[Nota]:
    """JSON do juiz -> notas normalizadas em [0, 1]. Levanta ValueError se o formato vier errado."""
    dados = json.loads(conteudo)
    notas = []
    for c in CRITERIOS:
        bruto = int(dados[c]["nota"])
        if not 1 <= bruto <= 5:
            raise ValueError(f"nota fora de 1-5 em {c}: {bruto}")
        notas.append(Nota(f"juiz_{c}", (bruto - 1) / 4, str(dados[c].get("motivo", ""))[:300]))
    comp = dados["comparacao_referencia"]
    veredito = str(comp["veredito"]).strip().lower()
    if veredito not in _VEREDITO:
        raise ValueError(f"veredito invalido: {veredito}")
    notas.append(Nota("juiz_vs_referencia", _VEREDITO[veredito], f"{veredito}: {str(comp.get('motivo', ''))[:300]}"))
    notas.append(Nota("juiz_media", round(media([n.valor for n in notas[:len(CRITERIOS)]]) or 0.0, 4)))
    return notas


def julgar(llm: Any, fatos: Dict[str, Any], referencia: str, candidata: str, tentativas: int = 2) -> List[Nota]:
    """Chama o juiz (json_mode, temperatura 0). Formato invalido: tenta de novo; esgotou, devolve `juiz_falhou`."""
    mensagens = mensagens_juiz(fatos, referencia, candidata)
    erro = ""
    for _ in range(tentativas):
        msg = llm.chat(mensagens, json_mode=True, temperature=0.0, max_tokens=900)
        try:
            return interpretar_juiz(msg.content)
        except (ValueError, KeyError, TypeError) as exc:  # json.JSONDecodeError e ValueError
            erro = f"{type(exc).__name__}: {str(exc)[:120]}"
            mensagens = mensagens + [{"role": "assistant", "content": msg.content or ""},
                                     {"role": "user", "content": f"Formato invalido ({erro}). Responda so com o JSON pedido."}]
    return [Nota("juiz_falhou", 1.0, erro)]
