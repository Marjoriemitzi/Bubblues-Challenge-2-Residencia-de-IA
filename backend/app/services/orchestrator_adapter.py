"""Adaptador entre o Orquestrador LangGraph (orchestrator/) + data-pipeline e a API FastAPI."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Sequence

from ..config import ensure_repo_paths, get_settings
from ..db import get_connection
from ..regions import find_region_in_text, normalizar
from ..schemas.discovery import (
    CoordinatesSchema,
    InterpretedIntentSchema,
    RecommendationsResultSchema,
    ScoreDecompositionSchema,
    VerifiedVenueSchema,
)
from ..schemas.member import MemberProfileSchema
from .meeting_service import horario_de
from .slots_abertos import PostgresSlotsAbertos, SemSlotsAbertos, SlotsAbertos, bonus_slot_aberto

ensure_repo_paths()

import encontro as _encontro_mod  # noqa: E402
from orchestrator.contracts import (  # noqa: E402
    AccessibilityRequirements,
    EvidenceRecord,
    SearchItem,
    SpatialConstraints,
    StructuredRequest,
    TemporalConstraints,
)
from orchestrator.communication import communication_agent as formatador_comunicacao  # noqa: E402
from orchestrator.evidence_store import PostgresEvidenceStore  # noqa: E402
from orchestrator.communication_agent import criar_comunicacao  # noqa: E402
from orchestrator.group_agent import criar_grupo  # noqa: E402
from orchestrator.graph import run as run_graph  # noqa: E402
from orchestrator.observabilidade import observar  # noqa: E402
from orchestrator.retrieval_common import _pipeline as _data_pipeline  # noqa: E402
from orchestrator.retrieval_factory import montar_grafo  # noqa: E402
from orchestrator.validation_tool import EvidenceValidator  # noqa: E402

logger = logging.getLogger("bubbles.orchestrator_adapter")

DEFAULT_CATEGORIES = [
    "cafe", "park", "restaurant", "library", "arts_centre", "community_centre",
    "cinema", "museum", "garden", "bakery", "bar", "pub", "fast_food",
    "food_court", "pitch", "theatre", "gallery", "viewpoint",
]

_KIND_LABELS = {
    "cafe": "Cafeteria",
    "park": "Parque urbano",
    "restaurant": "Restaurante",
    "library": "Biblioteca",
    "arts_centre": "Centro cultural",
    "community_centre": "Centro comunitário",
    "cinema": "Cinema",
    "museum": "Museu",
    "garden": "Jardim",
    "bakery": "Padaria & café",
    "bar": "Bar",
    "pub": "Pub",
    "fast_food": "Lanchonete",
    "food_court": "Praça gastronômica",
    "pitch": "Quadra pública",
    "theatre": "Teatro",
    "gallery": "Galeria",
}

_TAG_BY_RANK = ("Alinhamento ótimo", "Alternativa equilibrada", "Sugestão para experimentar")
_TONE_BY_RANK = ("orange", "yellow", "brown")
_MONTHS_PT = ("JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ")
_WEEKDAYS_PT = ("SEG", "TER", "QUA", "QUI", "SEX", "SÁB", "DOM")

_OUT_OF_SCOPE_KEYWORDS = (
    "frete", "caminhão", "caminhao", "mudança", "mudanca", "carreto",
    "carregadores", "uber", "99pop", "entregar encomenda", "vender",
)
_IMPOSSIBLE_KEYWORDS = (
    "patinação no gelo", "patinacao no gelo", "narnia", "nárnia",
    "03:30", "3h30", "3:30 da madrugada", "marte",
)


def _gerar_pauta(interesses: List[str]) -> tuple[str, str, str]:
    fn = getattr(_encontro_mod, "_gerar_pauta_quebra_gelo", None)
    if callable(fn):
        topics = list(fn(interesses))
        if len(topics) >= 3:
            return (topics[0], topics[1], topics[2])
    base = [i for i in interesses if i] or ["convivência", "Brasília", "cultura"]
    return (
        f"O que vocês mais gostam de fazer no tempo livre sobre {base[0]}?",
        f"Qual lugar em Brasília combina melhor com {base[min(1, len(base) - 1)]}?",
        "Qual foi uma boa descoberta recente na cidade que vale compartilhar?",
    )


def _recomendar_zero_turn(perfil_base: Dict[str, Any], catalog: List[Dict[str, Any]], k: int = 3) -> List[Dict[str, Any]]:
    fn = getattr(_encontro_mod, "recomendar_zero_turn", None)
    if callable(fn):
        return list(fn(perfil_base, catalog, k=k))
    wheelchair_req = bool(perfil_base.get("wheelchair_required") or perfil_base.get("acessibilidade_fisica"))
    noise_tol = str(perfil_base.get("tolerancia_sensorial") or "indiferente").lower()
    filtered = []
    for item in catalog:
        tags = item.get("tags") or {}
        if wheelchair_req and str(tags.get("wheelchair", "")).lower() == "no":
            continue
        noise = str(tags.get("noise_level") or "").lower()
        if noise_tol == "baixo" and noise == "alto":
            continue
        filtered.append(item)
    picked: List[Dict[str, Any]] = []
    seen_cats = set()
    for item in filtered:
        cat = str(item.get("categoria") or "outro")
        if cat not in seen_cats:
            picked.append(item)
            seen_cats.add(cat)
        if len(picked) == k:
            break
    if len(picked) < k:
        for item in filtered:
            if item not in picked:
                picked.append(item)
            if len(picked) == k:
                break
    return picked


def _stricter_noise(a: str, b: str) -> str:
    order = {"baixo": 0, "moderado": 1, "indiferente": 2}
    return a if order.get(a, 2) <= order.get(b, 2) else b


_DIAS_SEMANA = (
    ("segunda", "Segunda", 0), ("terca", "Terça", 1), ("quarta", "Quarta", 2), ("quinta", "Quinta", 3),
    ("sexta", "Sexta", 4), ("sabado", "Sábado", 5), ("domingo", "Domingo", 6),
)


def dia_do_texto(texto: str) -> Optional[str]:
    """Dia pedido no texto livre ("Domingo", "Sexta", "Amanhã", "Hoje"), ou None.

    O contrato TemporalConstraints só guarda o turno; sem isto, "domingo de manhã" virava "amanhã de manhã" e o
    Slot de Pareamento ia para o dia errado. Lido aqui, antes do texto ser descartado (RNF02).
    """
    alvo = f" {normalizar(texto or '')} "
    for chave, rotulo, _ in _DIAS_SEMANA:
        if f" {chave} " in alvo:
            return rotulo
    if " fim de semana " in alvo or " fds " in alvo:
        return "Sábado"
    if " amanha " in alvo:
        return "Amanhã"
    if " hoje " in alvo:
        return "Hoje"
    return None


def _next_meeting_slot(when_label: str) -> tuple[str, str, str, str, str]:
    now = datetime.now(timezone.utc) - timedelta(hours=3)
    target = now + timedelta(days=1)
    low = (when_label or "").lower()
    chave = f" {normalizar(when_label or '')} "
    dia = next((num for nome, _, num in _DIAS_SEMANA if f" {nome} " in chave), None)
    if dia is not None:
        target = now + timedelta(days=(dia - now.weekday()) % 7 or 7)
    elif " hoje " in chave:
        target = now

    if "manhã" in low or "manha" in low:
        hours_range, open_until = "09:30 — 11:30", "19:00"
    elif "noite" in low:
        hours_range, open_until = "18:30 — 20:30", "22:00"
    else:
        hours_range, open_until = "15:00 — 17:00", "20:00"

    day = f"{target.day:02d}"
    month = _MONTHS_PT[target.month - 1]
    weekday = _WEEKDAYS_PT[target.weekday()]
    time_label = f"{when_label or 'Sábado à tarde'} · {hours_range}"
    return day, month, weekday, hours_range, time_label


def slot_do_pedido(when_label: str, now: Optional[datetime] = None) -> tuple[str, datetime]:
    """(turno, início) do Slot de Pareamento em que o Membro cairia escolhendo um card desta busca.

    Todos os cards de uma busca têm o mesmo dia e faixa de horário (vindos do `when` da intenção), então a
    chave do slot por local é place_id + este par — a mesma conta de `join_slot` (`horario_do_slot`).
    """
    day, month, _, hours_range, _ = _next_meeting_slot(when_label)
    return horario_de(hours_range, day, month, now or datetime.now(timezone.utc))


def _format_when_from_temporal(temporal: TemporalConstraints, dia: Optional[str] = None) -> str:
    slot_map = {
        "manha": "Manhã (09h — 12h)",
        "tarde": "Sábado à tarde",
        "noite": "Início da noite (18h — 21h)",
        "madrugada": "Madrugada",
    }
    turno_com_dia = {"manha": "pela manhã", "tarde": "à tarde", "noite": "à noite"}
    if temporal.specific_hours:
        return f"{dia} · {temporal.specific_hours}" if dia else temporal.specific_hours
    slot = (temporal.preferred_time_slot or "").lower() or None
    if dia:
        return f"{dia} {turno_com_dia.get(slot or 'tarde', slot)}"
    if slot:
        return slot_map.get(slot, temporal.preferred_time_slot)
    return "Sábado à tarde"


def _deterministic_nlu_fallback(
    raw_text: str,
    profile: MemberProfileSchema,
    request_id: str,
) -> StructuredRequest:
    text = (raw_text or "").strip()
    low = text.lower()

    if any(kw in low for kw in _OUT_OF_SCOPE_KEYWORDS):
        return StructuredRequest(
            request_id=request_id,
            raw_query=None,
            intent_valid=False,
            out_of_scope=True,
            out_of_scope_reason="Solicitação de serviço logístico/comercial fora do escopo de encontros sociais presenciais.",
            impossible_criteria=False,
            activity="serviço fora de escopo",
            target_amenities=[],
            vibe="indefinida",
            noise_tolerance="indiferente",
            spatial_constraints=SpatialConstraints(target_region=None, max_radius_km=profile.max_radius_km),
            temporal_constraints=TemporalConstraints(),
            accessibility_requirements=AccessibilityRequirements(),
            search_vector_focus=[],
        )

    if any(kw in low for kw in _IMPOSSIBLE_KEYWORDS):
        return StructuredRequest(
            request_id=request_id,
            raw_query=None,
            intent_valid=False,
            out_of_scope=False,
            impossible_criteria=True,
            impossible_criteria_reason="Combinação de critérios inviável ou inexistente nos espaços públicos verificados do DF.",
            activity="critérios incompatíveis",
            target_amenities=[],
            vibe="indefinida",
            noise_tolerance="indiferente",
            spatial_constraints=SpatialConstraints(target_region=None, max_radius_km=profile.max_radius_km),
            temporal_constraints=TemporalConstraints(),
            accessibility_requirements=AccessibilityRequirements(),
            search_vector_focus=[],
        )

    amenities: List[str] = []
    if any(w in low for w in ("café", "cafe", "chá", "cha", "padaria")):
        amenities.append("cafe")
    if any(w in low for w in ("parque", "caminhada", "ar livre", "jardim", "pet", "cachorro")):
        amenities.append("park")
    if any(w in low for w in ("livro", "leitura", "biblioteca", "livraria")):
        amenities.append("library")
    if any(w in low for w in ("exposição", "exposicao", "cultura", "arte", "oficina", "cerâmica", "museu", "galeria")):
        amenities.append("arts_centre")
    if any(w in low for w in ("cinema", "filme")):
        amenities.append("cinema")
    if any(w in low for w in ("restaurante", "almoço", "almoco", "sushi", "japonês", "vegano")):
        amenities.append("restaurant")
    if any(w in low for w in ("jogo", "tabuleiro", "bar", "pub", "cerveja")):
        amenities.append("pub")
    if not amenities:
        amenities = ["cafe", "park"]

    region = find_region_in_text(raw_text) or profile.region

    preferred_slot = None
    if any(w in low for w in ("manhã", "manha", "matinal", "cedo")):
        preferred_slot = "manha"
    elif any(w in low for w in ("tarde", "almoço", "almoco")):
        preferred_slot = "tarde"
    elif any(w in low for w in ("noite", "22h", "jantar")):
        preferred_slot = "noite"

    wheelchair_req = profile.wheelchair_required or any(
        w in low for w in ("cadeirante", "cadeira de rodas", "sem escadas", "rampa", "acessível", "acessivel", "pcd")
    )
    elder_req = any(w in low for w in ("idoso", "idosa", "terceira idade", "minha faixa etária"))

    noise_from_text = "indiferente"
    if any(w in low for w in ("calmo", "tranquilo", "silencioso", "discreto", "pouco barulhento")):
        noise_from_text = "baixo"
    elif "moderado" in low:
        noise_from_text = "moderado"
    noise_tolerance = _stricter_noise(noise_from_text, profile.noise_tolerance)

    vibe = "tranquilo e acolhedor" if noise_tolerance == "baixo" else "descontraído"
    activity = text[:80].strip().rstrip(".") or "encontro em grupo"

    return StructuredRequest(
        request_id=request_id,
        raw_query=None,
        intent_valid=True,
        out_of_scope=False,
        impossible_criteria=False,
        activity=activity,
        target_amenities=amenities[:3],
        vibe=vibe,
        noise_tolerance=noise_tolerance,  # type: ignore[arg-type]
        spatial_constraints=SpatialConstraints(
            target_region=region,
            max_radius_km=profile.max_radius_km,
        ),
        temporal_constraints=TemporalConstraints(preferred_time_slot=preferred_slot),
        accessibility_requirements=AccessibilityRequirements(
            wheelchair_required=wheelchair_req,
            elder_friendly=elder_req,
            pet_friendly=("pet" in low or "cachorro" in low),
        ),
        search_vector_focus=[vibe, *amenities[:2]],
    )


def structured_request_to_intent(
    req: StructuredRequest,
    profile: MemberProfileSchema,
    dia: Optional[str] = None,
) -> InterpretedIntentSchema:
    if not req.intent_valid:
        status_val = "OUT_OF_SCOPE" if req.out_of_scope else "NO_RESULTS"
        reason = req.out_of_scope_reason or req.impossible_criteria_reason or "Pedido fora do escopo."
    else:
        status_val = "VALID"
        reason = req.clarification_needed

    wheelchair_req = bool(req.accessibility_requirements.wheelchair_required or profile.wheelchair_required)
    noise = _stricter_noise(req.noise_tolerance, profile.noise_tolerance)
    region_name = req.spatial_constraints.target_region or profile.region or "Plano Piloto"
    radius_km = float(req.spatial_constraints.max_radius_km or profile.max_radius_km or 5.0)
    target_category = req.target_amenities[0] if req.target_amenities else "cafe"

    return InterpretedIntentSchema(
        status=status_val,  # type: ignore[arg-type]
        reason=reason,
        activity=req.activity,
        vibe=req.vibe,
        noiseTolerance=noise,  # type: ignore[arg-type]
        when=_format_when_from_temporal(req.temporal_constraints, dia),
        region=f"{region_name} · até {radius_km:g} km",
        maxRadiusKm=radius_km,
        wheelchairRequired=wheelchair_req,
        targetCategory=target_category,
    )


def intent_to_structured_request(
    intent: InterpretedIntentSchema,
    request_id: str,
) -> StructuredRequest:
    region_clean = intent.region.split("·")[0].strip() if intent.region else None
    low_when = (intent.when or "").lower()
    slot = None
    if "manhã" in low_when or "manha" in low_when:
        slot = "manha"
    elif "tarde" in low_when:
        slot = "tarde"
    elif "noite" in low_when:
        slot = "noite"

    return StructuredRequest(
        request_id=request_id,
        raw_query=None,
        intent_valid=(intent.status == "VALID"),
        out_of_scope=(intent.status == "OUT_OF_SCOPE"),
        out_of_scope_reason=intent.reason if intent.status == "OUT_OF_SCOPE" else None,
        impossible_criteria=(intent.status == "NO_RESULTS"),
        impossible_criteria_reason=intent.reason if intent.status == "NO_RESULTS" else None,
        activity=intent.activity,
        target_amenities=[intent.target_category] if intent.target_category else ["cafe"],
        vibe=intent.vibe,
        noise_tolerance=intent.noise_tolerance,
        spatial_constraints=SpatialConstraints(
            target_region=region_clean,
            max_radius_km=intent.max_radius_km,
        ),
        temporal_constraints=TemporalConstraints(preferred_time_slot=slot),
        accessibility_requirements=AccessibilityRequirements(
            wheelchair_required=intent.wheelchair_required,
        ),
        search_vector_focus=[intent.activity, intent.vibe, intent.target_category],
    )


def search_item_to_verified_venue(
    item: SearchItem,
    evidence: Optional[EvidenceRecord],
    *,
    rank_index: int,
    when_label: str,
    vibe: str,
    region_fallback: str,
    interests: Sequence[str] = (),
) -> VerifiedVenueSchema:
    tags = item.osm_tags or {}
    amenity = item.amenity or "cafe"
    kind = _KIND_LABELS.get(amenity, amenity.replace("_", " ").title())
    region = tags.get("addr:suburb") or region_fallback or "Brasília"
    street = tags.get("addr:street")
    address = item.address or (f"{street}, {region}, Brasília - DF" if street else f"{region}, Brasília - DF")

    raw_wc = str(tags.get("wheelchair", "")).strip().lower()
    wheelchair = raw_wc if raw_wc in ("yes", "limited", "no") else "limited"

    raw_noise = str(tags.get("noise_level") or tags.get("nivel_ruido") or "baixo").strip().lower()
    noise_level = raw_noise if raw_noise in ("baixo", "moderado", "alto") else "baixo"

    osm_type = (evidence.osm_reference.osm_type if evidence else item.osm_type) or "node"
    osm_id = (evidence.osm_reference.osm_id if evidence else item.osm_id) or 0
    osm_url = (
        evidence.osm_reference.osm_link
        if evidence
        else f"https://www.openstreetmap.org/{osm_type}/{osm_id}"
    )
    osm_label = f"OSM {osm_type}/{osm_id}"

    day, month, weekday, hours_range, time_label = _next_meeting_slot(when_label)
    open_until = tags.get("opening_hours") or "20:00"
    if len(open_until) > 22:
        open_until = open_until[:22]

    sd = item.score_decomposition
    score_decomp = ScoreDecompositionSchema(
        vector=round(sd.vector_contribution, 4),
        distance=round(sd.distance_contribution, 4),
        reputation=round(sd.reputation_contribution, 4),
        compatibility=round(sd.compatibility_contribution, 4),
        total=round(item.final_score, 4),
    )

    notes = (evidence.grounding_notes if evidence else []) or []
    match_reason = (
        notes[0]
        if notes
        else f"Local público verificado no OpenStreetMap, compatível com {vibe} a {item.distance_km:.1f} km."
    )

    icebreakers = _gerar_pauta(list(interests) or [kind, vibe])

    idx = min(rank_index, 2)
    return VerifiedVenueSchema(
        placeId=str(item.place_id),
        name=item.name,
        amenity=amenity,
        kind=kind,
        region=region,
        address=address,
        distanceKm=round(float(item.distance_km), 2),
        distanceLabel=f"{item.distance_km:.1f} km de distância",
        time=time_label,
        dateDay=day,
        dateMonth=month,
        dateWeekday=weekday,
        hoursRange=hours_range,
        openUntil=open_until,
        rating="4.7",
        googleRating=4.7,
        appRating=4.8,
        groupSize=4,
        tone=_TONE_BY_RANK[idx],  # type: ignore[arg-type]
        tag=_TAG_BY_RANK[idx],
        vibe=vibe or "tranquilo",
        noiseLevel=noise_level,  # type: ignore[arg-type]
        wheelchair=wheelchair,  # type: ignore[arg-type]
        isPublicVerified=True,
        osmUrl=osm_url,
        osmLabel=osm_label,
        matchReason=match_reason,
        icebreakers=icebreakers,
        categories=[amenity],
        scoreDecomposition=score_decomp,
    )


class DiscoveryService:
    """Serviço de descoberta que integra NLUAgent, LangGraph e Zero-Turn ao PostgreSQL."""

    def __init__(
        self,
        *,
        categories_loader: Optional[Callable[[], List[str]]] = None,
        zero_turn_catalog_loader: Optional[Callable[[MemberProfileSchema, Optional[CoordinatesSchema]], List[Dict[str, Any]]]] = None,
        slots_abertos: Optional[SlotsAbertos] = None,
    ) -> None:
        self._categories_loader = categories_loader
        self._zero_turn_catalog_loader = zero_turn_catalog_loader
        self._slots_abertos = slots_abertos

    def _slots(self) -> SlotsAbertos:
        if self._slots_abertos is not None:
            return self._slots_abertos
        return PostgresSlotsAbertos() if get_settings().busca_favorecer_slot_aberto else SemSlotsAbertos()

    def _contar_slots(self, place_ids: Sequence[str], turno: str, inicio: datetime) -> Dict[str, int]:
        """Contagem de pessoas por slot aberto. Falha aqui nunca derruba a busca: só perde o sinal."""
        try:
            return self._slots().contar(place_ids, turno, inicio)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Slots abertos indisponíveis (%s); busca segue sem o sinal.", type(exc).__name__)
            return {}

    def _buscar_com_prioridade(self, turno: str, inicio: datetime) -> Callable[..., dict]:
        """`busca.buscar` que sobe, entre os candidatos dentro do raio do Membro, os locais com slot aberto.

        Entra no grafo pelo colaborador `buscar_fn` (o mesmo nos modos llm e deterministic): os candidatos,
        o score e o gate de auditoria (RNF01) não mudam; só a ordem, e o registro de evidência guarda o bônus.
        """
        buscar = _data_pipeline()[0].buscar

        def prioridade(place_ids: Sequence[str]) -> Dict[str, float]:
            contagem = self._contar_slots(place_ids, turno, inicio)
            return {pid: bonus_slot_aberto(n) for pid, n in contagem.items()}

        def buscar_fn(*args: Any, **kwargs: Any) -> dict:
            return buscar(*args, prioridade=prioridade, **kwargs)

        return buscar_fn

    def _load_categories(self) -> List[str]:
        if self._categories_loader is not None:
            return self._categories_loader()
        try:
            with get_connection(autocommit=True, dict_cursor=False) as conn:
                rows = conn.execute(
                    "SELECT DISTINCT categoria FROM places WHERE categoria IS NOT NULL ORDER BY categoria"
                ).fetchall()
                cats = [r[0] for r in rows if r[0]]
                return cats or DEFAULT_CATEGORIES
        except Exception:
            return DEFAULT_CATEGORIES

    def interpret_intent(
        self,
        raw_text: str,
        profile: MemberProfileSchema,
        request_id: Optional[str] = None,
    ) -> InterpretedIntentSchema:
        req_id = request_id or f"nlu-{uuid.uuid4().hex[:10]}"
        settings = get_settings()
        structured: Optional[StructuredRequest] = None

        if settings.has_deepseek_key:
            try:
                from orchestrator.llm_client import LLMClient  # noqa: PLC0415
                from orchestrator.nlu_agent import NLUAgent  # noqa: PLC0415

                nlu = NLUAgent(LLMClient(), self._load_categories())
                out = nlu({"request_id": req_id, "raw_query": raw_text})
                structured = StructuredRequest.model_validate(out["structured_request"])
            except Exception as exc:
                logger.warning("NLUAgent LLM indisponível (%s); usando extrator determinístico.", type(exc).__name__)

        if structured is None:
            structured = _deterministic_nlu_fallback(raw_text, profile, req_id)

        return structured_request_to_intent(structured, profile, dia_do_texto(raw_text))

    def recommend(
        self,
        intent: InterpretedIntentSchema,
        *,
        page_offset: int = 0,
        coordinates: Optional[CoordinatesSchema] = None,
        request_id: Optional[str] = None,
    ) -> List[VerifiedVenueSchema]:
        """v1: só os cards. Sem Group_Agent e com o formatador sem LLM (a v1 não devolve o texto da resposta)."""
        return self._recomendar(intent, page_offset=page_offset, request_id=request_id, com_grupo=False).venues

    def recommend_v2(
        self,
        intent: InterpretedIntentSchema,
        *,
        page_offset: int = 0,
        coordinates: Optional[CoordinatesSchema] = None,
        request_id: Optional[str] = None,
        interests: Sequence[str] = (),
    ) -> RecommendationsResultSchema:
        """v2: cards + resposta do Communication_Agent + destaque e pauta do Group_Agent."""
        return self._recomendar(intent, page_offset=page_offset, request_id=request_id, com_grupo=True,
                                interests=interests)

    def _recomendar(
        self,
        intent: InterpretedIntentSchema,
        *,
        page_offset: int,
        request_id: Optional[str],
        com_grupo: bool,
        interests: Sequence[str] = (),
    ) -> RecommendationsResultSchema:
        if intent.status != "VALID":
            return RecommendationsResultSchema(venues=[])

        req_id = request_id or f"rec-{uuid.uuid4().hex[:10]}"
        structured_req = intent_to_structured_request(intent, req_id)
        settings = get_settings()

        k_fetch = min(10, (page_offset + 1) * 3)
        mode = settings.retrieval_mode if settings.has_deepseek_key else "deterministic"

        def _preparsed_nlu(_state: Dict[str, Any]) -> Dict[str, Any]:
            return {"structured_request": structured_req.model_dump(), "note": "structured_request pré-validado"}

        turno, inicio = slot_do_pedido(intent.when)
        extras: Dict[str, Any] = {"comunicacao": formatador_comunicacao}
        if com_grupo:
            # Communication_Agent (LLM, ou o formatador sem chave) sem áudio: a v2 devolve só o texto.
            extras = {"comunicacao": criar_comunicacao(), "grupo": criar_grupo(
                None if settings.has_deepseek_key else "deterministic",
                contar_slots=lambda ids: self._contar_slots(ids, turno, inicio),
                interesses=interests, offset=page_offset,
            )}
        validator = EvidenceValidator(store=PostgresEvidenceStore())
        graph = montar_grafo(
            _preparsed_nlu, modo=mode, k=k_fetch, validator=validator,
            buscar_fn=self._buscar_com_prioridade(turno, inicio), **extras,
        )
        state = run_graph(graph, "(estruturado)", req_id, audio_enabled=False)

        search_resp = state.get("search_response")
        evidences = state.get("evidence_records") or []
        if not search_resp or not search_resp.items:
            return RecommendationsResultSchema(venues=[], message=state.get("final_response") if com_grupo else None)

        ev_by_id = {e.place_id: e for e in evidences}
        items = search_resp.items[page_offset * 3 : (page_offset + 1) * 3]
        region_clean = intent.region.split("·")[0].strip() if intent.region else "Brasília"
        plano = state.get("group_plan")
        no_slot = (dict(plano.open_slots) if plano is not None
                   else self._contar_slots([str(i.place_id) for i in items], turno, inicio) if items else {})
        ids = {str(i.place_id) for i in items}
        destaque = plano.highlight_place_id if plano is not None and plano.highlight_place_id in ids else None

        venues = []
        for idx, item in enumerate(items):
            venue = search_item_to_verified_venue(
                item,
                ev_by_id.get(item.place_id),
                rank_index=idx,
                when_label=intent.when,
                vibe=intent.vibe,
                region_fallback=region_clean,
                interests=interests,
            )
            update: Dict[str, Any] = {"open_slot_members": no_slot.get(str(item.place_id)) or None}
            if destaque == str(item.place_id) and len(plano.icebreakers) == 3:
                update["icebreakers"] = tuple(plano.icebreakers)  # pauta do Group_Agent vai para o encontro
            venues.append(venue.model_copy(update=update))

        return RecommendationsResultSchema(
            venues=venues,
            message=state.get("final_response") if com_grupo else None,
            highlightPlaceId=destaque,
            highlightReason=plano.highlight_reason if destaque else None,
        )

    def _load_zero_turn_catalog(
        self,
        profile: MemberProfileSchema,
        coordinates: Optional[CoordinatesSchema],
    ) -> List[Dict[str, Any]]:
        if self._zero_turn_catalog_loader is not None:
            return self._zero_turn_catalog_loader(profile, coordinates)

        lat = coordinates.latitude if coordinates else -15.7939
        lon = coordinates.longitude if coordinates else -47.8828
        radius_m = max(1000.0, float(profile.max_radius_km) * 1000.0)

        with get_connection(autocommit=True, dict_cursor=True) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        p.place_id, p.nome, p.categoria, p.tipo_categoria,
                        p.osm_id, p.osm_type, p.tags, p.nota_google, p.nota_app,
                        ST_Distance(
                            p.geom::geography,
                            ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography
                        ) AS distancia_m
                    FROM places p
                    WHERE p.osm_id IS NOT NULL
                      AND p.osm_type IS NOT NULL
                      AND ST_DWithin(
                          p.geom::geography,
                          ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography,
                          %s
                      )
                    ORDER BY distancia_m ASC
                    LIMIT 120
                    """,
                    (lon, lat, lon, lat, radius_m),
                )
                rows = cur.fetchall()

        return [
            {
                "place_id": str(r["place_id"]),
                "nome": r["nome"],
                "categoria": r["categoria"] or "cafe",
                "osm_id": r["osm_id"],
                "osm_type": r["osm_type"],
                "tags": r["tags"] or {},
                "nota_google": float(r["nota_google"]) if r["nota_google"] is not None else None,
                "nota_app": float(r["nota_app"]) if r["nota_app"] is not None else None,
                "distancia_m": float(r["distancia_m"] or 0.0),
                "is_public_verified": True,
            }
            for r in rows
        ]

    def recommend_zero_turn(
        self,
        profile: MemberProfileSchema,
        coordinates: Optional[CoordinatesSchema] = None,
    ) -> List[VerifiedVenueSchema]:
        # Tracing: só contagens, categorias e place_ids. Acessibilidade, tolerância sensorial e
        # interesses do Perfil Base não vão para o trace (dados pessoais, LGPD).
        with observar("zero_turn.carregar_catalogo", "retriever",
                      metadata={"com_coordenadas": coordinates is not None,
                                "raio_km": float(profile.max_radius_km)}) as obs:
            catalog = self._load_zero_turn_catalog(profile, coordinates)
            obs.update(output={"candidatos": len(catalog)})
        perfil_base = {
            "acessibilidade_fisica": profile.wheelchair_required,
            "wheelchair_required": profile.wheelchair_required,
            "tolerancia_sensorial": profile.noise_tolerance,
            "interesses": list(profile.interests),
        }
        with observar("zero_turn.selecionar", "chain",
                      metadata={"candidatos": len(catalog), "n_interesses": len(profile.interests)}) as obs:
            selected = _recomendar_zero_turn(perfil_base, catalog, k=3)
            obs.update(output={"place_ids": [str(loc["place_id"]) for loc in selected],
                               "categorias": [loc.get("categoria") for loc in selected]},
                       **({"level": "WARNING", "status_message": "nenhum local compatível"} if not selected else {}))
        venues: List[VerifiedVenueSchema] = []
        for idx, loc in enumerate(selected):
            dist_km = float(loc.get("distancia_m", 0.0)) / 1000.0
            tags = loc.get("tags") or {}
            item = SearchItem(
                rank=idx + 1,
                place_id=str(loc["place_id"]),
                name=str(loc["nome"]),
                amenity=str(loc.get("categoria") or "cafe"),
                distance_km=dist_km,
                cosine_similarity=0.75,
                final_score=0.78,
                score_decomposition={
                    "vector_contribution": 0.30,
                    "distance_contribution": 0.20,
                    "reputation_contribution": 0.12,
                    "compatibility_contribution": 0.16,
                    "sum_check": 0.78,
                },
                osm_id=loc.get("osm_id"),
                osm_type=loc.get("osm_type"),
                osm_tags={str(k): str(v) for k, v in tags.items()},
                is_public_verified=True,
            )
            venues.append(
                search_item_to_verified_venue(
                    item,
                    None,
                    rank_index=idx,
                    when_label="Sábado à tarde",
                    vibe="compatível com seu Perfil Base",
                    region_fallback=profile.region,
                    interests=profile.interests,
                )
            )
        return venues


_default_discovery_service = DiscoveryService()


def get_discovery_service() -> DiscoveryService:
    return _default_discovery_service
