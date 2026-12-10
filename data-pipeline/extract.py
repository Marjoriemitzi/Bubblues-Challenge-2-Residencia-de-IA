
import json
import os
import time
from pathlib import Path
import requests

# 1. Configuração da coleta
cidade = "Brasília"

# Servidor principal + espelhos (o principal costuma responder 502/504 sob carga).
# OVERPASS_URL força um servidor específico.
ENDPOINTS = (
    (os.environ["OVERPASS_URL"],) if os.getenv("OVERPASS_URL") else (
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
    )
)
TENTATIVAS = 3

# Criar as pastas antes de salvar qualquer arquivo
pasta_raw = Path("data/raw")
pasta_processed = Path("data/processed")

pasta_raw.mkdir(parents=True, exist_ok=True)
pasta_processed.mkdir(parents=True, exist_ok=True)

# 2. Consulta aos estabelecimentos no OpenStreetMap
consulta = """
[out:json][timeout:120];

area["name"="Distrito Federal"]["admin_level"="4"]->.df;

(
 nwr["amenity"~"^(restaurant|cafe|fast_food|food_court|bar|pub|ice_cream|biergarten)$"]["name"](area.df);
 nwr["amenity"~"^(cinema|theatre|library|arts_centre|community_centre)$"]["name"](area.df);
 nwr["leisure"~"^(park|garden|nature_reserve|playground|sports_centre|fitness_centre|pitch|bowling_alley|stadium|water_park)$"]["name"](area.df);
 nwr["tourism"~"^(museum|attraction|viewpoint|zoo|aquarium|gallery)$"]["name"](area.df);
 nwr["shop"~"^(mall|bakery)$"]["name"](area.df);
);

out center tags;
"""

# 3. Consulta do limite geográfico do Distrito Federal
consulta_limite = """
[out:json][timeout:120];

rel["name"="Distrito Federal"]["admin_level"="4"];

out geom;
"""

headers = {
    "User-Agent": "pipeline-brasilia/1.0 (projeto-estudo)"
}

def consultar(query: str) -> dict:
    """POST na Overpass, tentando os espelhos em sequência com backoff."""
    espera = 10
    for tentativa in range(1, TENTATIVAS + 1):
        for url in ENDPOINTS:
            try:
                r = requests.post(url, data={"data": query}, headers=headers, timeout=150)
                if r.status_code == 200:
                    return r.json()
                print(f"{url}: HTTP {r.status_code}")
            except (requests.RequestException, ValueError) as erro:
                print(f"{url}: {type(erro).__name__}")
        print(f"Tentativa {tentativa}/{TENTATIVAS} falhou; aguardando {espera}s")
        time.sleep(espera)
        espera *= 2
    raise RuntimeError("Overpass indisponível em todos os servidores")


# 4. Realizar a coleta
print(f"Iniciando coleta de dados em {cidade}...")

dados = consultar(consulta)

print("Estabelecimentos coletados!")

# 5. Coletar o limite geográfico do DF
dados_limite = consultar(consulta_limite)

print("Limite do Distrito Federal coletado!")

# 6. Salvar os arquivos JSON
with open(pasta_raw / "estabelecimentos.json", "w", encoding="utf-8") as arquivo:
    json.dump(dados, arquivo, ensure_ascii=False, indent=4)

with open(pasta_processed / "limite_df.json", "w", encoding="utf-8") as arquivo:
    json.dump(dados_limite, arquivo, ensure_ascii=False, indent=2)

print("Dados brutos e limite geográfico salvos com sucesso!")

# 7. Exibir os resultados
elementos = dados.get("elements", [])

print("Coleta concluída!")
print(f"Total de estabelecimentos: {len(elementos)}")

for estabelecimento in elementos[:5]:
    tags = estabelecimento.get("tags", {})

    nome = tags.get("name", "Sem nome")

    categoria = (
        tags.get("amenity")
        or tags.get("leisure")
        or tags.get("tourism")
        or tags.get("shop")
        or "Não identificada"
    )

    latitude = estabelecimento.get("lat")
    longitude = estabelecimento.get("lon")

    # Vias e relações podem ter coordenadas em center
    if latitude is None:
        centro = estabelecimento.get("center", {})
        latitude = centro.get("lat")
        longitude = centro.get("lon")

    print("----------------------------")
    print(f"Nome: {nome}")
    print(f"Categoria: {categoria}")
    print(f"Latitude: {latitude}")
    print(f"Longitude: {longitude}")
