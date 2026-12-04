FROM apache/airflow:2.10.2-python3.11

# Dependencias das DAGs: o pipeline OSM (pandas/shapely) e a geracao de embeddings
# (sentence-transformers). O torch vem da wheel CPU-only.
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu \
    "psycopg[binary]>=3.1" \
    "httpx>=0.27" \
    "pydantic>=2.7" \
    "python-dotenv" \
    "requests>=2.31" \
    "pandas" \
    "shapely" \
    "sentence-transformers>=3.0"
