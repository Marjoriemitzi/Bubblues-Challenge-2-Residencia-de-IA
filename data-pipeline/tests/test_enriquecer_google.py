from enriquecer_google import avaliar_candidato_google, enriquecer_lote
from score import calcular_score, fator_reputacao


class _FakeCursor:
    def __init__(self, rows):
        self._rows = rows
        self.description = [
            ("place_id",),
            ("osm_type",),
            ("osm_id",),
            ("nome",),
            ("cidade",),
            ("latitude",),
            ("longitude",),
        ]

    def execute(self, sql, params=None):
        return self

    def fetchall(self):
        return self._rows

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _FakeConn:
    def __init__(self, rows):
        self.rows = rows
        self.executados = []

    def cursor(self):
        return _FakeCursor(self.rows)

    def execute(self, sql, params=None):
        self.executados.append((sql, params))


def test_pareamento_prioriza_maior_similaridade_e_menor_distancia():
    places = [
        {
            "id": "places/longe",
            "displayName": {"text": "Café da Vila Unidade 2"},
            "location": {"latitude": -15.7950, "longitude": -47.8825},
            "rating": 4.2,
            "userRatingCount": 15,
        },
        {
            "id": "places/exato",
            "displayName": {"text": "Café da Vila"},
            "location": {"latitude": -15.79415, "longitude": -47.8825},
            "rating": 4.7,
            "userRatingCount": 142,
            "reviews": [{"text": {"text": "Ambiente silencioso e agradável."}}],
        },
    ]
    res = avaliar_candidato_google("Café da Vila", -15.7941, -47.8825, places)
    assert res["status"] == "encontrado"
    assert res["google_place_id"] == "places/exato"
    assert float(res["nota_google"]) == 4.7
    assert res["total_avaliacoes"] == 142
    assert "Ambiente silencioso" in (res["reviews_resumo"] or "")


def test_rejeita_homonimo_distante():
    places = [
        {
            "id": "places/far",
            "displayName": {"text": "Café da Vila"},
            "location": {"latitude": -15.8300, "longitude": -47.9100},
            "rating": 4.9,
            "userRatingCount": 300,
        }
    ]
    res = avaliar_candidato_google("Café da Vila", -15.7941, -47.8825, places, max_dist_m=200.0)
    assert res["status"] == "ambiguo"
    assert res["nota_google"] is None


def test_enriquecer_lote_sincroniza_e_invalida_embedding_com_resumo():
    conn = _FakeConn(
        rows=[
            (1, "node", 1001, "Café da Vila", "Brasília", -15.7941, -47.8825),
            (2, "node", 1002, "Lugar Inexistente XYZ", "Brasília", -15.7950, -47.8830),
        ]
    )

    def fake_fetcher(nome, cidade, latitude, longitude, api_key):
        if "Vila" in nome:
            return [
                {
                    "id": "places/1",
                    "displayName": {"text": "Café da Vila"},
                    "location": {"latitude": latitude, "longitude": longitude},
                    "rating": 4.5,
                    "userRatingCount": 50,
                    "reviews": [{"text": {"text": "Ótimo café para ler."}}],
                }
            ]
        return []

    resumo = enriquecer_lote(conn, api_key="fake-key", fetcher=fake_fetcher)
    assert resumo == {"processados": 2, "encontrados": 1, "nao_encontrados": 1, "ambiguos": 0, "erros": 0}
    sqls = [sql for sql, _ in conn.executados]
    assert any("SET embedding = NULL" in sql for sql in sqls)
    assert any("total_avaliacoes_google = g.total_avaliacoes" in sql for sql in sqls)


def test_media_bayesiana_evita_nota_perfeita_com_poucas_avaliacoes():
    val_poucas, orig_poucas = fator_reputacao(5.0, None, total_avaliacoes_google=1)
    val_muitas, orig_muitas = fator_reputacao(4.6, None, total_avaliacoes_google=200)
    assert orig_poucas == "nota_google_bayes"
    assert orig_muitas == "nota_google_bayes"
    assert val_muitas > val_poucas

    # Retrocompatibilidade quando total_avaliacoes_google=None
    val_legado, orig_legado = fator_reputacao(4.5, None)
    assert orig_legado == "nota_google"
    assert abs(val_legado - 0.9) < 1e-9

    # Integridade matematica exigida pelo EvidenceValidator (< 1e-5)
    fatores, total = calcular_score(
        similaridade=0.8,
        distancia_m=1000.0,
        nota_google=4.6,
        nota_app=4.8,
        tags={"wheelchair": "yes"},
        etiquetas_desejadas={"wheelchair": "yes"},
        total_avaliacoes_google=120,
    )
    assert abs(sum(f["contribuicao"] for f in fatores) - total) < 1e-9

def test_falha_transitoria_nao_grava_e_o_local_volta_na_proxima():
    conn = _FakeConn(rows=[(1, "node", 1001, "Café da Vila", "Brasília", -15.7941, -47.8825)])

    def fetcher_429(**_):
        raise RuntimeError("HTTP 429")

    resumo = enriquecer_lote(conn, api_key="fake-key", fetcher=fetcher_429)
    assert resumo["erros"] == 1
    assert not any("INSERT INTO google_avaliacoes" in sql for sql, _ in conn.executados)


def test_chave_recusada_aborta_o_lote_sem_marcar_os_locais():
    import pytest

    from enriquecer_google import GooglePlacesConfigError

    conn = _FakeConn(
        rows=[
            (1, "node", 1001, "Café da Vila", "Brasília", -15.7941, -47.8825),
            (2, "node", 1002, "Outro Café", "Brasília", -15.7950, -47.8830),
        ]
    )
    chamadas = []

    def fetcher_403(**kw):
        chamadas.append(kw["nome"])
        raise GooglePlacesConfigError("HTTP 403")

    with pytest.raises(GooglePlacesConfigError):
        enriquecer_lote(conn, api_key="chave-errada", fetcher=fetcher_403)
    assert chamadas == ["Café da Vila"]
    assert conn.executados == []


def test_consulta_traduz_http_403_em_erro_de_configuracao(monkeypatch):
    import io
    import urllib.error

    import pytest

    import enriquecer_google
    from enriquecer_google import GooglePlacesConfigError, consultar_places_api

    def urlopen_403(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, io.BytesIO(b"{}"))

    monkeypatch.setattr(enriquecer_google.urllib.request, "urlopen", urlopen_403)
    with pytest.raises(GooglePlacesConfigError):
        consultar_places_api("Café", "Brasília", -15.79, -47.88, api_key="x")
