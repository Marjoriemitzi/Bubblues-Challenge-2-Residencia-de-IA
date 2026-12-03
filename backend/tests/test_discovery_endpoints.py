"""Testes dos endpoints REST de Descoberta (/api/intent, /api/recommendations, /zero-turn)."""

from __future__ import annotations

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.schemas.discovery import ScoreDecompositionSchema, VerifiedVenueSchema
from backend.app.services.orchestrator_adapter import DiscoveryService, get_discovery_service


def _fake_venue(place_id: str = "2723", name: str = "Saboretto Cafés Especiais") -> VerifiedVenueSchema:
    return VerifiedVenueSchema(
        placeId=place_id,
        name=name,
        amenity="cafe",
        kind="Cafeteria",
        region="Asa Sul",
        address="CLS 115, Asa Sul, Brasília - DF",
        distanceKm=1.4,
        distanceLabel="1.4 km de distância",
        time="Sábado à tarde · 15:00 — 17:00",
        dateDay="05",
        dateMonth="DEZ",
        dateWeekday="SÁB",
        hoursRange="15:00 — 17:00",
        openUntil="20:00",
        rating="4.8",
        googleRating=4.7,
        appRating=4.9,
        groupSize=4,
        tone="orange",
        tag="Alinhamento ótimo",
        vibe="tranquilo",
        noiseLevel="baixo",
        wheelchair="yes",
        isPublicVerified=True,
        osmUrl="https://www.openstreetmap.org/node/11913506269",
        osmLabel="OSM node/11913506269",
        matchReason="Estabelecimento verificado e público no OpenStreetMap.",
        icebreakers=("Tópico 1", "Tópico 2", "Tópico 3"),
        categories=["cafe"],
        scoreDecomposition=ScoreDecompositionSchema(
            vector=0.34,
            distance=0.20,
            reputation=0.14,
            compatibility=0.18,
            total=0.86,
        ),
    )


def test_post_intent_valido_e_abstencoes():
    fake_svc = DiscoveryService(categories_loader=lambda: ["cafe", "park", "restaurant"])
    app = create_app()
    app.dependency_overrides[get_discovery_service] = lambda: fake_svc

    with TestClient(app) as client:
        r_ok = client.post(
            "/api/intent",
            json={
                "rawText": "Quero um café tranquilo na Asa Sul no sábado à tarde",
                "profile": {"region": "Asa Sul", "wheelchairRequired": True, "noiseTolerance": "baixo"},
            },
        )
        assert r_ok.status_code == 200
        body = r_ok.json()
        assert body["status"] == "VALID"
        assert body["wheelchairRequired"] is True
        assert body["noiseTolerance"] == "baixo"
        assert body["targetCategory"] == "cafe"

        r_out = client.post(
            "/api/intent",
            json={"rawText": "Preciso de um frete com caminhão baú para mudança"},
        )
        assert r_out.status_code == 200
        assert r_out.json()["status"] == "OUT_OF_SCOPE"


def test_post_recommendations_retorna_verified_venues_em_camelcase():
    class FakeDiscovery(DiscoveryService):
        def recommend(self, intent, *, page_offset=0, coordinates=None, request_id=None):
            return [_fake_venue("2723", "Saboretto Cafés Especiais")]

    app = create_app()
    app.dependency_overrides[get_discovery_service] = lambda: FakeDiscovery()

    with TestClient(app) as client:
        r = client.post(
            "/api/recommendations",
            json={
                "intent": {
                    "status": "VALID",
                    "activity": "tomar café",
                    "vibe": "tranquilo",
                    "noiseTolerance": "baixo",
                    "when": "Sábado à tarde",
                    "region": "Asa Sul · até 5 km",
                    "maxRadiusKm": 5.0,
                    "wheelchairRequired": True,
                    "targetCategory": "cafe",
                },
                "pageOffset": 0,
                "coordinates": {"latitude": -15.81, "longitude": -47.90},
            },
        )
        assert r.status_code == 200
        venues = r.json()
        assert len(venues) == 1
        assert venues[0]["placeId"] == "2723"
        assert venues[0]["isPublicVerified"] is True
        assert venues[0]["scoreDecomposition"]["total"] == 0.86


def test_post_zero_turn_e_tratamento_503_quando_banco_offline():
    catalogo = [
        {
            "place_id": "10",
            "nome": "Café Acessível",
            "categoria": "cafe",
            "osm_id": 100,
            "osm_type": "node",
            "tags": {"wheelchair": "yes", "noise_level": "baixo"},
            "distancia_m": 200.0,
            "is_public_verified": True,
        },
        {
            "place_id": "11",
            "nome": "Parque da Cidade",
            "categoria": "park",
            "osm_id": 101,
            "osm_type": "way",
            "tags": {"wheelchair": "yes", "noise_level": "moderado"},
            "distancia_m": 500.0,
            "is_public_verified": True,
        },
        {
            "place_id": "12",
            "nome": "CCBB Brasília",
            "categoria": "arts_centre",
            "osm_id": 102,
            "osm_type": "way",
            "tags": {"wheelchair": "yes", "noise_level": "baixo"},
            "distancia_m": 900.0,
            "is_public_verified": True,
        },
    ]
    app = create_app()
    app.dependency_overrides[get_discovery_service] = lambda: DiscoveryService(
        zero_turn_catalog_loader=lambda _p, _c: catalogo
    )

    with TestClient(app) as client:
        r = client.post(
            "/api/recommendations/zero-turn",
            json={"profile": {"wheelchairRequired": True, "noiseTolerance": "baixo"}},
        )
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 3
        assert len({v["amenity"] for v in data}) == 3

    # Simula PostgreSQL offline -> 503 limpo
    class OfflineDiscovery(DiscoveryService):
        def recommend_zero_turn(self, profile, coordinates=None):
            raise psycopg.OperationalError("connection refused")

    app.dependency_overrides[get_discovery_service] = lambda: OfflineDiscovery()
    with TestClient(app) as client:
        r_off = client.post("/api/recommendations/zero-turn", json={"profile": {}})
        assert r_off.status_code == 503
