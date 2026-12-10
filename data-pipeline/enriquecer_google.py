"""Enriquece locais do OSM via Google Places API (New) e sincroniza places."""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv() -> bool:
        return False

from busca import conectar

PLACES_TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = (
    "places.id,places.displayName,places.location,"
    "places.rating,places.userRatingCount,places.reviews"
)
DEFAULT_TTL_DAYS = 30
DEFAULT_MAX_DIST_M = 200.0
DEFAULT_BIAS_RADIUS_M = 250.0
# Respostas que nao melhoram repetindo (chave invalida, API desativada, requisicao malformada).
HTTP_ERROS_DE_CONFIGURACAO = (400, 401, 403)


class GooglePlacesConfigError(RuntimeError):
    """Chave ou requisicao rejeitada pela API: repetir com os proximos locais so gastaria cota."""


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    raio_terra_m = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * raio_terra_m * math.asin(min(1.0, math.sqrt(a)))


def _normalizar_texto(texto: Optional[str]) -> str:
    if not texto:
        return ""
    norm = unicodedata.normalize("NFKD", texto.casefold())
    sem_acento = "".join(ch for ch in norm if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9\s]", " ", sem_acento)


def similaridade_nome(nome_osm: str, nome_google: Optional[str]) -> float:
    toks_osm = {t for t in _normalizar_texto(nome_osm).split() if len(t) > 1}
    toks_goo = {t for t in _normalizar_texto(nome_google).split() if len(t) > 1}
    if not toks_osm or not toks_goo:
        return 0.0
    inter = len(toks_osm & toks_goo)
    menor = min(len(toks_osm), len(toks_goo))
    return inter / menor if menor else 0.0


def _resumir_reviews(reviews: Optional[List[Dict[str, Any]]], max_chars: int = 400) -> Optional[str]:
    if not reviews:
        return None
    trechos: List[str] = []
    for rev in reviews[:5]:
        txt = ((rev.get("text") or {}).get("text") or "").strip()
        if txt:
            trechos.append(re.sub(r"\s+", " ", txt))
    if not trechos:
        return None
    return " | ".join(trechos)[:max_chars].rstrip()


def avaliar_candidato_google(
    nome_osm: str,
    lat_osm: float,
    lon_osm: float,
    places: List[Dict[str, Any]],
    max_dist_m: float = DEFAULT_MAX_DIST_M,
) -> Dict[str, Any]:
    if not places:
        return {
            "status": "nao_encontrado",
            "google_place_id": None,
            "display_name": None,
            "nota_google": None,
            "total_avaliacoes": None,
            "reviews_resumo": None,
            "match_distancia_m": None,
        }

    melhor: Optional[Tuple[Tuple[float, float], float, Dict[str, Any]]] = None
    for place in places:
        loc = place.get("location") or {}
        lat_g = loc.get("latitude")
        lon_g = loc.get("longitude")
        if lat_g is None or lon_g is None:
            continue
        dist = haversine_m(lat_osm, lon_osm, float(lat_g), float(lon_g))
        display_name = ((place.get("displayName") or {}).get("text")) or ""
        sim_nome = similaridade_nome(nome_osm, display_name)
        if dist <= max_dist_m and sim_nome >= 0.4:
            chave = (-sim_nome, dist)
            if melhor is None or chave < melhor[0]:
                melhor = (chave, dist, place)

    if melhor is None:
        return {
            "status": "ambiguo",
            "google_place_id": None,
            "display_name": None,
            "nota_google": None,
            "total_avaliacoes": None,
            "reviews_resumo": None,
            "match_distancia_m": None,
        }

    _, dist_escolhida, place_escolhido = melhor
    rating_raw = place_escolhido.get("rating")
    nota = round(float(rating_raw), 2) if rating_raw is not None else None
    if nota is not None:
        nota = max(0.0, min(5.0, nota))
    total_raw = place_escolhido.get("userRatingCount")
    total_av = max(0, int(total_raw)) if total_raw is not None else 0

    return {
        "status": "encontrado",
        "google_place_id": place_escolhido.get("id"),
        "display_name": ((place_escolhido.get("displayName") or {}).get("text")),
        "nota_google": nota,
        "total_avaliacoes": total_av,
        "reviews_resumo": _resumir_reviews(place_escolhido.get("reviews")),
        "match_distancia_m": round(dist_escolhida, 2),
    }


def consultar_places_api(
    nome: str,
    cidade: Optional[str],
    latitude: float,
    longitude: float,
    api_key: str,
    timeout_s: float = 10.0,
) -> List[Dict[str, Any]]:
    query_txt = f"{nome}, {cidade}" if cidade else f"{nome}, Brasília, DF"
    payload = {
        "textQuery": query_txt,
        "languageCode": "pt-BR",
        "maxResultCount": 3,
        "locationBias": {
            "circle": {
                "center": {"latitude": float(latitude), "longitude": float(longitude)},
                "radius": DEFAULT_BIAS_RADIUS_M,
            }
        },
    }
    req = urllib.request.Request(
        PLACES_TEXT_SEARCH_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": FIELD_MASK,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return body.get("places") or []
    except urllib.error.HTTPError as exc:
        if exc.code in HTTP_ERROS_DE_CONFIGURACAO:
            raise GooglePlacesConfigError(
                f"Google Places recusou a requisicao (HTTP {exc.code}): confira GOOGLE_PLACES_API_KEY "
                "e se a Places API (New) esta ativa no projeto."
            ) from exc
        raise RuntimeError(f"Falha na chamada ao Google Places para '{nome}': HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Falha na chamada ao Google Places para '{nome}': {exc}") from exc


def selecionar_pendentes(
    conexao: Any,
    limite: int = 25,
    categoria: Optional[str] = None,
    ttl_dias: int = DEFAULT_TTL_DAYS,
) -> List[Dict[str, Any]]:
    corte = datetime.now(timezone.utc) - timedelta(days=ttl_dias)
    sql = """
        SELECT p.place_id, p.osm_type, p.osm_id, p.nome, p.cidade, p.latitude, p.longitude
        FROM places p
        LEFT JOIN google_avaliacoes g
          ON g.osm_type = p.osm_type AND g.osm_id = p.osm_id
        WHERE p.osm_id IS NOT NULL
          AND p.osm_type IS NOT NULL
          AND (%(categoria)s::text IS NULL OR p.categoria = %(categoria)s::text)
          AND (g.osm_id IS NULL OR g.atualizado_em < %(corte)s OR g.status = 'erro')
        ORDER BY p.place_id
        LIMIT %(limite)s
    """
    with conexao.cursor() as cur:
        cur.execute(sql, {"categoria": categoria, "corte": corte, "limite": limite})
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def salvar_avaliacao(conexao: Any, osm_type: str, osm_id: int, dados: Dict[str, Any]) -> None:
    sql = """
        INSERT INTO google_avaliacoes (
            osm_type, osm_id, google_place_id, display_name,
            nota_google, total_avaliacoes, reviews_resumo,
            match_distancia_m, status, atualizado_em
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
        ON CONFLICT (osm_type, osm_id) DO UPDATE SET
            google_place_id = EXCLUDED.google_place_id,
            display_name = EXCLUDED.display_name,
            nota_google = EXCLUDED.nota_google,
            total_avaliacoes = EXCLUDED.total_avaliacoes,
            reviews_resumo = EXCLUDED.reviews_resumo,
            match_distancia_m = EXCLUDED.match_distancia_m,
            status = EXCLUDED.status,
            atualizado_em = NOW()
    """
    conexao.execute(
        sql,
        (
            osm_type,
            int(osm_id),
            dados.get("google_place_id"),
            dados.get("display_name"),
            dados.get("nota_google"),
            dados.get("total_avaliacoes"),
            dados.get("reviews_resumo"),
            dados.get("match_distancia_m"),
            dados["status"],
        ),
    )


def sincronizar_notas_em_places(conexao: Any) -> None:
    conexao.execute(
        """
        UPDATE places p
        SET
            nota_google = g.nota_google,
            total_avaliacoes_google = g.total_avaliacoes
        FROM google_avaliacoes g
        WHERE p.osm_type = g.osm_type
          AND p.osm_id = g.osm_id
          AND g.status = 'encontrado'
          AND g.nota_google IS NOT NULL
        """
    )


def invalidar_embedding_lugar(conexao: Any, osm_type: str, osm_id: int) -> None:
    """Marca embedding como NULL para gerar_embeddings.py reprocessar com reviews_resumo."""
    conexao.execute(
        "UPDATE places SET embedding = NULL WHERE osm_type = %s AND osm_id = %s",
        (osm_type, int(osm_id)),
    )


def enriquecer_lote(
    conexao: Any,
    api_key: str,
    limite: int = 25,
    categoria: Optional[str] = None,
    ttl_dias: int = DEFAULT_TTL_DAYS,
    max_dist_m: float = DEFAULT_MAX_DIST_M,
    pausa_ms: int = 0,
    dry_run: bool = False,
    fetcher: Callable[..., List[Dict[str, Any]]] = consultar_places_api,
) -> Dict[str, int]:
    pendentes = selecionar_pendentes(conexao, limite=limite, categoria=categoria, ttl_dias=ttl_dias)
    resumo = {"processados": len(pendentes), "encontrados": 0, "nao_encontrados": 0, "ambiguos": 0, "erros": 0}

    for idx, item in enumerate(pendentes):
        try:
            places = fetcher(
                nome=item["nome"],
                cidade=item.get("cidade"),
                latitude=float(item["latitude"]),
                longitude=float(item["longitude"]),
                api_key=api_key,
            )
            avaliacao = avaliar_candidato_google(
                nome_osm=item["nome"],
                lat_osm=float(item["latitude"]),
                lon_osm=float(item["longitude"]),
                places=places,
                max_dist_m=max_dist_m,
            )
        except GooglePlacesConfigError:
            # Chave/API com problema: falha a tarefa (o Airflow mostra) em vez de marcar o lote inteiro.
            if not dry_run and resumo["encontrados"] > 0:
                sincronizar_notas_em_places(conexao)
            raise
        except Exception:
            # Falha transitoria (cota 429, 5xx, timeout): nao grava nada, o local volta na proxima execucao.
            # Gravar "erro" com atualizado_em=NOW() o tiraria da fila por DEFAULT_TTL_DAYS.
            resumo["erros"] += 1
            continue

        status = avaliacao["status"]
        if status == "encontrado":
            resumo["encontrados"] += 1
        elif status == "nao_encontrado":
            resumo["nao_encontrados"] += 1
        else:
            resumo["ambiguos"] += 1

        if not dry_run:
            salvar_avaliacao(conexao, item["osm_type"], int(item["osm_id"]), avaliacao)
            if status == "encontrado" and avaliacao.get("reviews_resumo"):
                invalidar_embedding_lugar(conexao, item["osm_type"], int(item["osm_id"]))

        if pausa_ms > 0 and idx + 1 < len(pendentes):
            time.sleep(pausa_ms / 1000.0)

    if not dry_run and resumo["encontrados"] > 0:
        sincronizar_notas_em_places(conexao)

    return resumo


def main() -> None:
    raiz_env = Path(__file__).resolve().parents[1] / ".env"
    load_dotenv(dotenv_path=raiz_env)
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limite", type=int, default=25)
    parser.add_argument("--categoria", type=str, default=None)
    parser.add_argument("--ttl-dias", type=int, default=DEFAULT_TTL_DAYS)
    parser.add_argument("--max-dist-m", type=float, default=DEFAULT_MAX_DIST_M)
    parser.add_argument("--pausa-ms", type=int, default=100)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    api_key = (os.getenv("GOOGLE_PLACES_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError("Configure GOOGLE_PLACES_API_KEY no ambiente ou no .env")

    with conectar() as conexao:
        resumo = enriquecer_lote(
            conexao=conexao,
            api_key=api_key,
            limite=args.limite,
            categoria=args.categoria,
            ttl_dias=args.ttl_dias,
            max_dist_m=args.max_dist_m,
            pausa_ms=args.pausa_ms,
            dry_run=args.dry_run,
        )
    print(json.dumps(resumo, ensure_ascii=False))


if __name__ == "__main__":
    main()