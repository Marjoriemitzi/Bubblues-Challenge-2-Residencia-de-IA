"""Busca hibrida de lugares (PostGIS + pgvector) com registro de evidencia."""

import argparse
import json
import math
import os
import uuid
from datetime import datetime, timezone

try:
    import psycopg
    from psycopg.rows import dict_row
    from psycopg.types.json import Jsonb
except ImportError:
    psycopg = None
    dict_row = None

    def Jsonb(valor):
        return valor

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv():
        return False

from score import (
    PESOS,
    atende_barreiras,
    calcular_score,
    chave_ordenacao,
    etiquetas_usadas,
    link_osm,
    validar_evidencia,
)

DIMENSAO_EMBEDDING = 768
FATOR_AMPLIACAO_RAIO = 2.0

SQL_CANDIDATOS = """
    SELECT
        p.place_id, p.nome, p.categoria, p.tipo_categoria,
        p.latitude, p.longitude, p.osm_id, p.osm_type,
        p.tags, p.nota_google, p.total_avaliacoes_google, p.nota_app,
        ST_Distance(p.geom::geography, o.ponto) AS distancia_m,
        1 - (p.embedding <=> %(vetor)s::vector) AS similaridade
    FROM places p
    CROSS JOIN (
        SELECT ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography AS ponto
    ) o
    WHERE p.embedding IS NOT NULL
      AND (%(tipos)s::text[] IS NULL OR p.categoria = ANY(%(tipos)s::text[]))
      AND p.osm_id IS NOT NULL AND p.osm_type IS NOT NULL
      AND (NOT %(exigir_acessibilidade)s OR COALESCE(LOWER(p.tags->>'wheelchair'), '') = 'yes')
      AND (NOT %(bloquear_ruido_alto)s OR COALESCE(LOWER(p.tags->>'noise_level'), LOWER(p.tags->>'nivel_ruido'), '') <> 'alto')
      AND ST_DWithin(p.geom::geography, o.ponto, %(raio)s)
"""


def conectar():
    """Abre uma conexao em autocommit com as configuracoes do .env."""
    if psycopg is None:
        raise RuntimeError("Instale psycopg para conectar ao PostgreSQL.")
    load_dotenv()
    senha = os.getenv("DB_PASSWORD")
    if not senha:
        raise RuntimeError("Configure DB_PASSWORD no arquivo .env")
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "pipeline_brasilia"),
        user=os.getenv("DB_USER", "postgres"),
        password=senha,
        autocommit=True,
    )


def vetor_para_texto(vetor):
    return "[" + ",".join(repr(float(v)) for v in vetor) + "]"


def _validar_parametros(latitude, longitude, embedding, raio_m, k):
    if not -90 <= latitude <= 90:
        raise ValueError("Latitude invalida.")
    if not -180 <= longitude <= 180:
        raise ValueError("Longitude invalida.")
    if raio_m <= 0:
        raise ValueError("O raio deve ser maior que zero.")
    if k < 1:
        raise ValueError("k deve ser pelo menos 1.")
    if len(embedding) != DIMENSAO_EMBEDDING:
        raise ValueError(f"O embedding deve ter {DIMENSAO_EMBEDDING} dimensoes.")
    if not all(math.isfinite(v) for v in embedding):
        raise ValueError("O embedding contem valores nao finitos.")
    if not any(embedding):
        raise ValueError("O embedding nao pode ser o vetor nulo: o cosseno e indefinido.")


def _candidatos(
    conexao,
    latitude,
    longitude,
    vetor,
    tipos,
    raio_m,
    exigir_acessibilidade=False,
    bloquear_ruido_alto=False,
):
    with conexao.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            SQL_CANDIDATOS,
            {
                "lat": latitude,
                "lon": longitude,
                "vetor": vetor,
                "tipos": tipos,
                "raio": raio_m,
                "exigir_acessibilidade": exigir_acessibilidade,
                "bloquear_ruido_alto": bloquear_ruido_alto,
            },
        )
        return cursor.fetchall()


def _pontuar(linha, etiquetas_desejadas):
    fatores, total = calcular_score(
        linha["similaridade"],
        linha["distancia_m"],
        linha["nota_google"],
        linha["nota_app"],
        linha["tags"],
        etiquetas_desejadas,
        total_avaliacoes_google=linha.get("total_avaliacoes_google"),
    )
    return {"linha": linha, "fatores": fatores, "total": total}


def _resultado(posicao, pontuado, etiquetas_desejadas):
    linha = pontuado["linha"]
    return {
        "posicao": posicao,
        "local": {
            "place_id": linha["place_id"],
            "nome": linha["nome"],
            "categoria": linha["categoria"],
            "latitude": linha["latitude"],
            "longitude": linha["longitude"],
            "distancia_m": linha["distancia_m"],
        },
        "osm_url": link_osm(linha["osm_type"], linha["osm_id"]),
        "osm": {"osm_id": linha["osm_id"], "osm_type": linha["osm_type"], "tags": linha["tags"]},
        "etiquetas_usadas": etiquetas_usadas(
            linha["tipo_categoria"], linha["categoria"], linha["tags"], etiquetas_desejadas
        ),
        "fatores": pontuado["fatores"],
        "score_total": pontuado["total"],
    }


def _status(quantidade, k):
    if quantidade == 0:
        return "sem_resultado"
    return "completo" if quantidade >= k else "parcial"


def _buscar_elegiveis(
    conexao,
    latitude,
    longitude,
    vetor,
    tipos,
    raio_m,
    etiquetas_desejadas,
    tolerancia_efetiva,
):
    exigir_acessibilidade = (
        str(etiquetas_desejadas.get("wheelchair", "")).strip().casefold() == "yes"
    )
    bloquear_ruido_alto = tolerancia_efetiva in ("baixo", "moderado")
    linhas = _candidatos(
        conexao,
        latitude,
        longitude,
        vetor,
        tipos,
        raio_m,
        exigir_acessibilidade=exigir_acessibilidade,
        bloquear_ruido_alto=bloquear_ruido_alto,
    )
    return [
        linha
        for linha in linhas
        if atende_barreiras(
            linha["tags"],
            etiquetas_desejadas,
            tolerancia_sensorial=tolerancia_efetiva,
        )
    ]


def buscar(
    conexao,
    latitude,
    longitude,
    embedding_consulta,
    raio_m=1000,
    tipos=None,
    k=3,
    etiquetas_desejadas=None,
    texto_consulta=None,
    tolerancia_ruido="indiferente",
    tolerancia_sensorial=None,
    prioridade=None,
):
    """Devolve o top-k com decomposicao e grava (e confirma) o registro de evidencia.

    `tipos` filtra por `places.categoria` (ex.: ["cafe", "park"]). Se houver menos
    de k candidatos elegiveis, o raio e ampliado uma unica vez.

    Quando o raio e ampliado, os elegiveis DENTRO do raio pedido vem sempre primeiro (sao menos de k, entao
    todos entram) e os de fora so completam a lista: a ampliacao preenche vagas, nao troca um lugar perto
    por um mais longe que pontuou melhor.

    `prioridade` (opcional): funcao que recebe os place_ids elegiveis DENTRO do raio pedido (nunca os
    do raio ampliado) e devolve {place_id: bonus}. O bonus so muda a ORDEM (score + bonus); o score e
    a decomposicao continuam os da formula, e o registro guarda os bonus aplicados. Os candidatos sao
    os mesmos de sempre: nenhum local entra por causa do bonus (RNF01).
    """
    _validar_parametros(latitude, longitude, embedding_consulta, raio_m, k)
    tipos = [t.strip().lower() for t in tipos] if tipos else None
    etiquetas_desejadas = etiquetas_desejadas or {}
    tolerancia_efetiva = str(
        tolerancia_sensorial or tolerancia_ruido or "indiferente"
    ).strip().casefold()
    vetor = vetor_para_texto(embedding_consulta)

    raio_final = raio_m
    linhas = _buscar_elegiveis(
        conexao,
        latitude,
        longitude,
        vetor,
        tipos,
        raio_final,
        etiquetas_desejadas,
        tolerancia_efetiva,
    )
    ampliado = len(linhas) < k
    if ampliado:
        raio_final = raio_m * FATOR_AMPLIACAO_RAIO
        linhas = _buscar_elegiveis(
            conexao,
            latitude,
            longitude,
            vetor,
            tipos,
            raio_final,
            etiquetas_desejadas,
            tolerancia_efetiva,
        )

    bonus = {}
    if prioridade is not None:
        no_raio = [str(linha["place_id"]) for linha in linhas if linha["distancia_m"] <= raio_m]
        if no_raio:
            bonus = {
                str(pid): float(b)
                for pid, b in (prioridade(no_raio) or {}).items()
                if str(pid) in set(no_raio) and b and b > 0
            }

    pontuados = sorted(
        (_pontuar(linha, etiquetas_desejadas) for linha in linhas),
        key=lambda p: (
            p["linha"]["distancia_m"] > raio_m,  # so pesa quando ampliou: sem ampliacao, todos estao no raio
            *chave_ordenacao(
                p["total"] + bonus.get(str(p["linha"]["place_id"]), 0.0),
                p["linha"]["distancia_m"],
                p["linha"]["osm_type"],
                p["linha"]["osm_id"],
            ),
        ),
    )
    resultados = [
        _resultado(posicao, pontuado, etiquetas_desejadas)
        for posicao, pontuado in enumerate(pontuados[:k], start=1)
    ]

    registro = {
        "consulta_id": str(uuid.uuid4()),
        "criada_em": datetime.now(timezone.utc).isoformat(),
        "consulta": {
            "texto": texto_consulta,
            "latitude": latitude,
            "longitude": longitude,
            "tipos": tipos,
            "k": k,
            "etiquetas_desejadas": etiquetas_desejadas,
            "tolerancia_sensorial": tolerancia_efetiva,
        },
        "raio": {"solicitado_m": raio_m, "final_m": raio_final, "ampliado": ampliado},
        "status": _status(len(resultados), k),
        "total_candidatos": len(linhas),
        "pesos": PESOS,
        "resultados": resultados,
    }
    if bonus:
        registro["prioridade"] = {"bonus_ordenacao": bonus}
    validar_evidencia(registro)
    _registrar_evidencia(conexao, registro)
    return registro


def _registrar_evidencia(conexao, registro):
    conexao.execute(
        "INSERT INTO evidencias_busca (consulta_id, criada_em, registro) VALUES (%s, %s, %s)",
        (registro["consulta_id"], registro["criada_em"], Jsonb(registro)),
    )
    conexao.commit()


def main():
    parser = argparse.ArgumentParser(description="Executa uma busca e imprime a evidencia.")
    parser.add_argument("texto")
    parser.add_argument("--lat", type=float, required=True)
    parser.add_argument("--lon", type=float, required=True)
    parser.add_argument("--raio", type=float, default=1000)
    parser.add_argument("--tipo", action="append", help="Pode ser repetido.")
    parser.add_argument("-k", type=int, default=3)
    parser.add_argument("--etiqueta", action="append", default=[], metavar="CHAVE=VALOR")
    parser.add_argument(
        "--tolerancia-sensorial",
        default="indiferente",
        choices=("baixo", "moderado", "indiferente"),
    )
    args = parser.parse_args()

    from gerar_embeddings import gerar_embedding_consulta

    with conectar() as conexao:
        registro = buscar(
            conexao,
            args.lat,
            args.lon,
            gerar_embedding_consulta(args.texto),
            raio_m=args.raio,
            tipos=args.tipo,
            k=args.k,
            etiquetas_desejadas=dict(e.split("=", 1) for e in args.etiqueta),
            texto_consulta=args.texto,
            tolerancia_sensorial=args.tolerancia_sensorial,
        )
    print(json.dumps(registro, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
