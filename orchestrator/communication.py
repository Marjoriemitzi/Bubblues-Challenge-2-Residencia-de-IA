from .perfil import resolver_perfil as _get_profile


def _get(obj, key, default=None):
    """Acessa campos de dicionários ou modelos Pydantic."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _format_metadata(value):
    """Formata metadados existentes, sem criar características."""
    if isinstance(value, (list, tuple, set)):
        return ", ".join(str(item) for item in value)
    if isinstance(value, dict):
        return ", ".join(f"{k}: {v}" for k, v in value.items())
    return str(value) if value is not None else ""


def _build_justification(evidence, profile):
    notes = _get(evidence, "grounding_notes", []) or []
    tags = _get(evidence, "matched_tags", []) or []

    parts = [str(note) for note in notes if note]

    if tags:
        parts.append(
            "Características registradas no OpenStreetMap: "
            + _format_metadata(tags)
        )

    if not parts:
        return "Não há detalhes adicionais registrados nas evidências."

    return " ".join(parts)


def _num(valor):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def raios_da_busca(state):
    """(raio pedido, raio aplicado) em km; None no que nao veio."""
    espacial = _get(state.get("structured_request"), "spatial_constraints", {})
    filtros = _get(state.get("search_response"), "applied_filters", {})
    return _num(_get(espacial, "max_radius_km")), _num(_get(filtros, "radius_km"))


# O NLU devolve o turno como codigo sem acento; o aviso e lido pelo usuario (e falado).
_TURNOS = {"manha": "manhã", "sabado": "sábado"}


def calcular_avisos(state, evidencias):
    """Avisos obrigatorios sobre os lugares apresentados (`evidencias`, na ordem em que aparecem).

    Calculados em codigo e usados pelo formatador e pelo Communication Agent LLM.
    """
    avisos = []
    pedido, aplicado = raios_da_busca(state)
    filtros = _get(state.get("search_response"), "applied_filters", {})
    if _get(filtros, "expanded_once", False) or (pedido and aplicado and aplicado > pedido):
        texto = (
            f"O raio da busca foi ampliado de {pedido:g} km para {aplicado:g} km porque não havia resultados "
            "suficientes no raio pedido, então os lugares podem estar mais longe do que o desejado."
            if pedido and aplicado
            else "O raio da busca foi ampliado porque não havia resultados suficientes."
        )
        avisos.append({"tipo": "raio", "texto": texto})

    temporal = _get(state.get("structured_request"), "temporal_constraints", {})
    turno = _get(temporal, "preferred_time_slot")
    horario = " ".join(x for x in (_TURNOS.get(turno, turno), _get(temporal, "specific_hours")) if x)
    if horario:
        sem_horario = [
            _get(e, "place_name") for e in evidencias
            if not any(str(n).startswith("Horário de funcionamento") for n in (_get(e, "grounding_notes", []) or []))
        ]
        if sem_horario:
            avisos.append({
                "tipo": "horario",
                "texto": f"Não foi possível confirmar no OpenStreetMap o horário pedido ('{horario}') para: "
                         + ", ".join(sem_horario) + ". Vale confirmar com o local antes de ir.",
            })
    return avisos


def communication_agent(state):
    """Apresenta recomendações auditadas e justificadas por evidências."""

    # Desvios sem recomendacao: falha anterior e pedido que nao chegou a ser interpretado.
    if state.get("error"):
        return {
            "final_response": (
                "Desculpe, não consegui concluir sua busca com segurança neste "
                "momento. Por favor, tente novamente em alguns instantes."
            )
        }

    request = state.get("structured_request")
    if request is None:
        return {
            "final_response": (
                "Não foi possível interpretar sua solicitação no momento. "
                "Você pode tentar reformular o pedido?"
            )
        }

    if _get(request, "out_of_scope", False):
        reason = _get(request, "out_of_scope_reason")
        return {
            "final_response": (
                f"Não consigo atender a esse pedido porque ele está fora "
                f"do escopo da busca. Motivo: {reason}. "
                "Tente buscar locais públicos ou estabelecimentos da região."
            )
        }

    if _get(request, "impossible_criteria", False):
        reason = _get(request, "impossible_criteria_reason")
        return {
            "final_response": (
                f"Não foi possível encontrar uma combinação viável dos "
                f"critérios solicitados. Motivo: {reason}. "
                "Você pode flexibilizar algum requisito ou ampliar a região."
            )
        }

    clarification = _get(request, "clarification_needed")
    if clarification:
        return {"final_response": str(clarification)}

    search_response = state.get("search_response") or {}
    items = _get(search_response, "items", []) or []
    evidence_records = state.get("evidence_records", []) or []

    # Somente evidências aprovadas na verificação de integridade.
    approved = [
        evidence for evidence in evidence_records
        if _get(_get(evidence, "integrity_test", {}), "passed", False)
    ]

    if not approved:
        return {
            "final_response": (
                "Não encontrei locais com evidências suficientes para "
                "recomendar com segurança. Você pode ampliar o raio da "
                "busca ou flexibilizar algum critério?"
            )
        }

    items_by_id = {
        _get(item, "place_id"): item
        for item in items
    }

    approved.sort(
        key=lambda evidence: float(_get(evidence, "total_score", 0) or 0),
        reverse=True
    )

    profile = _get_profile(state)

    if profile == "helena":
        introduction = (
            "Encontrei estas opções para você. "
            "Veja as informações com calma:"
        )
    elif profile == "carla":
        introduction = (
            "Separei os locais mais compatíveis com sua busca. "
            "Confira os destaques:"
        )
    else:
        introduction = "Confira os locais aprovados na validação:"

    response = [introduction]
    apresentadas = []

    for position, evidence in enumerate(approved[:3], start=1):
        place_id = _get(evidence, "place_id")
        item = items_by_id.get(place_id)

        if item is None:
            continue

        name = _get(evidence, "place_name")
        address = _get(item, "address") or "Endereço não informado"
        distance = _get(item, "distance_km")

        if not name:
            continue

        distance_text = (
            f"{distance:.2f} km"
            if distance is not None
            else "Distância não informada"
        )

        justification = _build_justification(evidence, profile)
        osm_reference = _get(evidence, "osm_reference", {})
        osm_link = _get(osm_reference, "osm_link")

        if profile == "helena":
            place_text = (
                f"{position}. {name}\n"
                f"Endereço: {address}\n"
                f"Distância: {distance_text}\n"
                f"Por que foi recomendado: {justification}"
            )
        else:
            place_text = (
                f"{position}. {name}\n"
                f"Localização: {address}\n"
                f"Distância: {distance_text}\n"
                f"Destaques: {justification}"
            )

        if osm_link:
            place_text += f"\nFonte OSM: {osm_link}"

        response.append(place_text)
        apresentadas.append(evidence)

    if len(response) == 1:
        return {
            "final_response": (
                "Não foi possível relacionar as evidências aprovadas aos "
                "locais encontrados. Tente realizar uma nova busca."
            )
        }

    avisos = calcular_avisos(state, apresentadas)
    if avisos:
        response.append("Avisos:\n" + "\n".join(f"- {a['texto']}" for a in avisos))

    return {"final_response": "\n\n".join(response)}


