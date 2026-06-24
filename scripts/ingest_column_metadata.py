"""
Ingest KPI_CATALOG and SCHEMA_REGISTRY into hospital_column_metadata Milvus collection.
Run this after create_collections.py if the column metadata collection is empty.
"""
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import pandas as pd
from pymilvus import connections, Collection
from app.config.embedding import get_embedding

connections.connect(alias="default", host="localhost", port="19530")

col_collection = Collection("hospital_column_metadata")

col_texts   = []
col_vectors = []

# ── KPI Catalog ──────────────────────────────────────────────────────────────
kpi_catalog = pd.read_csv(ROOT_DIR / "app" / "metadata" / "KPI_CATALOG.csv")
for _, row in kpi_catalog.iterrows():
    text = (
        f"table={row['table_name']} "
        f"column={row['column_name']} "
        f"kpi={row['kpi_name']} "
        f"agg={row['aggregation']}"
    )
    col_texts.append(text)
    col_vectors.append(get_embedding(text))
    print(f"  KPI: {text}")

# ── Schema Registry ───────────────────────────────────────────────────────────
schema_reg = pd.read_csv(ROOT_DIR / "app" / "metadata" / "SCHEMA_REGISTRY.csv")
for _, row in schema_reg.iterrows():
    text = (
        f"table={row['table_name']} "
        f"column={row['column_name']} "
        f"type={row['data_type']}"
    )
    col_texts.append(text)
    col_vectors.append(get_embedding(text))
    print(f"  COL: {text}")

# ── Insert ────────────────────────────────────────────────────────────────────
col_collection.insert([col_texts, col_vectors])
col_collection.flush()
print(f"\n✅ Inserted {len(col_texts)} column vectors")

# ── Index ─────────────────────────────────────────────────────────────────────
index_params = {
    "metric_type": "COSINE",
    "index_type":  "IVF_FLAT",
    "params":      {"nlist": 1024},
}
try:
    col_collection.create_index(field_name="vector", index_params=index_params)
    print("✅ Index created on hospital_column_metadata")
except Exception as e:
    print(f"ℹ️  Index: {e}")

# ── Load ──────────────────────────────────────────────────────────────────────
col_collection.load()
print(f"✅ Loaded hospital_column_metadata — {col_collection.num_entities} entities")
print("\n🎉 hospital_column_metadata ready!")
