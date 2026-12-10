"""Testes da camada de integração com o Orquestrador LangGraph e adaptadores de contrato."""

from __future__ import annotations

import pytest

from backend.app.schemas.member import MemberProfileSchema
from backend.app.services.orchestrator_adapter import (
    DiscoveryService,
    search_item_to_verified_venue,
)
from orchestrator.contracts import (
    EvidenceRecord,
    IntegrityTest,
    OsmReference,
    ScoreDecomposition,
    ScoreFactor,
    SearchItem,
)


def test_nlu_fallback_bloqueia_fora_de_escopo_e_impossivel():
    svc = DiscoveryService(categories_loader=lambda: ["cafe", "park", "restaurant"])
    profile = MemberProfileSchema()

    # TC-18: fora de escopo (frete)
    out_scope = svc.interpret_intent(
        "Preciso urgente de um frete com caminhão baú para transportar meus móveis.",
        profile,
    )
    assert out_scope.status == "OUT_OF_SCOPE"
    assert out_scope.reason

    # TC-17: critério impossível
    impossible = svc.interpret_intent(
        "Quero uma cafeteria vegana com pista de patinação no gelo às 03:30 da madrugada.",
        profile,
    )
    assert impossible.status == "NO_RESULTS"
    assert impossible.reason


def test_nlu_herda_hard_filters_do_perfil_base_adr0002():
    svc = DiscoveryService(categories_loader=lambda: ["cafe", "park"])
    perfil_helena = MemberProfileSchema(
        name="Helena Souza",
        region="Asa Sul",
        maxRadiusKm=5.0,
        wheelchairRequired=True,
        noiseTolerance="baixo",
    )

    # Mesmo que o texto não cite cadeira de rodas nem silêncio, o Perfil Base impõe os Hard Filters
    intent = svc.interpret_intent("Quero tomar um café na tarde de sábado", perfil_helena)
    assert intent.status == "VALID"
    assert intent.wheelchair_required is True
    assert intent.noise_tolerance == "baixo"
    assert intent.target_category == "cafe"
    assert "Asa Sul" in intent.region


def test_conversao_search_item_e_evidence_para_verified_venue():
    item = SearchItem(
        rank=1,
        place_id="2723",
        name="Saboretto Cafés Especiais",
        amenity="cafe",
        address="CLSW 300B, Sudoeste",
        distance_km=3.32,
        cosine_similarity=0.84,
        final_score=0.78,
        score_decomposition=ScoreDecomposition(
            vector_contribution=0.336,
            distance_contribution=0.15,
            reputation_contribution=0.114,
            compatibility_contribution=0.18,
            sum_check=0.78,
        ),
        osm_id=11913506269,
        osm_type="node",
        osm_tags={"wheelchair": "yes", "noise_level": "baixo", "opening_hours": "Mo-Su 09:00-19:00"},
        is_public_verified=True,
    )
    evidence = EvidenceRecord(
        evidence_id="EV-12345678",
        query_id="req-1",
        place_id="2723",
        place_name="Saboretto Cafés Especiais",
        osm_reference=OsmReference(
            osm_id=11913506269,
            osm_type="node",
            osm_link="https://www.openstreetmap.org/node/11913506269",
        ),
        matched_tags=["amenity=cafe", "wheelchair=yes"],
        factors=[
            ScoreFactor(
                factor_name="similaridade_vetorial",
                raw_value=0.84,
                normalized_value=0.84,
                weight=0.40,
                weighted_contribution=0.336,
            )
        ],
        total_score=0.78,
        integrity_test=IntegrityTest(
            sum_equals_total=True,
            all_factors_in_range_0_1=True,
            passed=True,
        ),
        grounding_notes=["Estabelecimento verificado e público no OpenStreetMap."],
    )

    venue = search_item_to_verified_venue(
        item,
        evidence,
        rank_index=0,
        when_label="Manhã (09h — 12h)",
        vibe="calmo",
        region_fallback="Asa Sul",
        interests=["leitura", "café"],
    )
    dumped = venue.model_dump(by_alias=True)
    assert dumped["placeId"] == "2723"
    assert dumped["isPublicVerified"] is True
    assert dumped["wheelchair"] == "yes"
    assert dumped["osmUrl"] == "https://www.openstreetmap.org/node/11913506269"
    assert dumped["scoreDecomposition"]["total"] == 0.78
    assert len(dumped["icebreakers"]) == 3


def test_zero_turn_respeita_barreiras_e_retorna_3_categorias_distintas():
    catalogo_fake = [
        {
            "place_id": "1",
            "nome": "Bar Barulhento",
            "categoria": "bar",
            "osm_id": 10,
            "osm_type": "node",
            "tags": {"wheelchair": "yes", "noise_level": "alto"},
            "distancia_m": 100.0,
            "is_public_verified": True,
        },
        {
            "place_id": "2",
            "nome": "Café Sem Rampa",
            "categoria": "cafe",
            "osm_id": 11,
            "osm_type": "node",
            "tags": {"wheelchair": "no", "noise_level": "baixo"},
            "distancia_m": 150.0,
            "is_public_verified": True,
        },
        {
            "place_id": "3",
            "nome": "Café Acessível",
            "categoria": "cafe",
            "osm_id": 12,
            "osm_type": "node",
            "tags": {"wheelchair": "yes", "noise_level": "baixo"},
            "distancia_m": 300.0,
            "is_public_verified": True,
        },
        {
            "place_id": "4",
            "nome": "Parque da Cidade",
            "categoria": "park",
            "osm_id": 13,
            "osm_type": "way",
            "tags": {"wheelchair": "yes", "noise_level": "moderado"},
            "distancia_m": 500.0,
            "is_public_verified": True,
        },
        {
            "place_id": "5",
            "nome": "Biblioteca Nacional",
            "categoria": "library",
            "osm_id": 14,
            "osm_type": "way",
            "tags": {"wheelchair": "yes", "noise_level": "baixo"},
            "distancia_m": 600.0,
            "is_public_verified": True,
        },
    ]
    svc = DiscoveryService(zero_turn_catalog_loader=lambda _p, _c: catalogo_fake)
    perfil = MemberProfileSchema(
        wheelchairRequired=True,
        noiseTolerance="baixo",
        interests=["leitura", "natureza"],
    )

    venues = svc.recommend_zero_turn(perfil)
    assert len(venues) == 3
    ids = {v.place_id for v in venues}
    assert ids == {"3", "4", "5"}
    assert len({v.amenity for v in venues}) == 3


# ---- dia pedido no texto (o contrato só guarda o turno) ---------------------------------------------
from backend.app.services.orchestrator_adapter import (  # noqa: E402
    _format_when_from_temporal,
    _next_meeting_slot,
    dia_do_texto,
)
from orchestrator.contracts import TemporalConstraints  # noqa: E402


@pytest.mark.parametrize(
    "texto, dia",
    [
        ("caminhada no parque domingo cedo", "Domingo"),
        ("bar na sexta à noite", "Sexta"),
        ("Café no sábado", "Sábado"),
        ("terça de manhã", "Terça"),
        ("algo no fim de semana", "Sábado"),
        ("amanhã à tarde", "Amanhã"),
        ("um café tranquilo", None),
        ("sextante e quartas de final", None),
    ],
)
def test_dia_do_texto(texto, dia):
    assert dia_do_texto(texto) == dia


def test_quando_combina_dia_e_turno():
    assert _format_when_from_temporal(TemporalConstraints(preferred_time_slot="manha"), "Domingo") == "Domingo pela manhã"
    assert _format_when_from_temporal(TemporalConstraints(preferred_time_slot="noite"), "Sexta") == "Sexta à noite"
    assert _format_when_from_temporal(TemporalConstraints(), "Domingo") == "Domingo à tarde"
    assert _format_when_from_temporal(TemporalConstraints(preferred_time_slot="manha")) == "Manhã (09h — 12h)"


@pytest.mark.parametrize("rotulo, dia_semana, faixa", [
    ("Domingo pela manhã", "DOM", "09:30 — 11:30"),
    ("Sexta à noite", "SEX", "18:30 — 20:30"),
    ("Terça à tarde", "TER", "15:00 — 17:00"),
])
def test_card_cai_no_dia_e_turno_pedidos(rotulo, dia_semana, faixa):
    _, _, weekday, hours_range, _ = _next_meeting_slot(rotulo)
    assert (weekday, hours_range) == (dia_semana, faixa)
