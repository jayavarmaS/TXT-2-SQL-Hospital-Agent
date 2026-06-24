"""
rebuild_collections.py

Full pipeline to rebuild Milvus collections after hospitals.csv changes:
  1. Drop existing Milvus collections
  2. Recreate collections with correct schema
  3. Reload PostgreSQL tables from CSV files
  4. Re-ingest enum metadata into Milvus
"""

import sys
from pathlib import Path

# ── project root ────────────────────────────────────────────────────────────
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

# ── imports ──────────────────────────────────────────────────────────────────
import pandas as pd
from sqlalchemy import create_engine
from pymilvus import (
    connections,
    FieldSchema,
    CollectionSchema,
    DataType,
    Collection,
    utility,
)
from app.config.embedding import get_embedding

# ── config ───────────────────────────────────────────────────────────────────
DATABASE_URL = (
    "postgresql+psycopg2://hospital_user:hospital_pass@localhost:5433/hospital_db"
)
DIMENSION = 3072

COLLECTION_NAMES = [
    "hospital_enum_metadata",
    "hospital_column_metadata",
]

CSV_FILES = {
    "hospitals":       "data/hospitals.csv",
    "doctors":         "data/doctors.csv",
    "departments":     "data/departments.csv",
    "patient_visits":  "data/patient_visits.csv",
    "hospital_metrics":"data/hospital_metrics.csv",
    "users":           "data/users.csv",
}

# ── step 1 : connect to Milvus ────────────────────────────────────────────────
print("\n━━━ STEP 1: Connect to Milvus ━━━")
connections.connect(alias="default", host="localhost", port="19530")
print("✅ Milvus connected")

# ── step 2 : drop old collections ────────────────────────────────────────────
print("\n━━━ STEP 2: Drop old collections ━━━")
for name in COLLECTION_NAMES:
    if utility.has_collection(name):
        utility.drop_collection(name)
        print(f"🗑️  Dropped {name}")
    else:
        print(f"⚠️  {name} did not exist — skipping drop")

# ── step 3 : recreate collections ────────────────────────────────────────────
print("\n━━━ STEP 3: Recreate collections ━━━")
fields = [
    FieldSchema(name="id",     dtype=DataType.INT64,         is_primary=True, auto_id=True),
    FieldSchema(name="text",   dtype=DataType.VARCHAR,       max_length=1000),
    FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR,  dim=DIMENSION),
]
schema = CollectionSchema(fields=fields, description="Hospital Metadata Collection")

for name in COLLECTION_NAMES:
    Collection(name=name, schema=schema)
    print(f"✅ Created {name}")

# ── step 4 : reload PostgreSQL from CSVs ─────────────────────────────────────
print("\n━━━ STEP 4: Reload PostgreSQL tables ━━━")
engine = create_engine(DATABASE_URL)

for table_name, file_path in CSV_FILES.items():
    full_path = ROOT_DIR / file_path
    print(f"  Loading {table_name} from {file_path} ...")
    df = pd.read_csv(full_path)
    df.to_sql(table_name, engine, if_exists="replace", index=False)
    print(f"  ✅ {len(df)} rows loaded into '{table_name}'")

# ── step 5 : ingest enum metadata into Milvus ────────────────────────────────
print("\n━━━ STEP 5: Ingest enum metadata into hospital_enum_metadata ━━━")
collection = Collection("hospital_enum_metadata")

queries = {
    "zone":       "SELECT DISTINCT zone FROM hospitals",
    "state":      "SELECT DISTINCT state FROM hospitals",
    "hospital":   "SELECT DISTINCT hospital_name FROM hospitals",
    "department": "SELECT DISTINCT department FROM departments",
    "role":       "SELECT DISTINCT role FROM users",
}

texts   = []
vectors = []

for field_name, query in queries.items():
    df = pd.read_sql(query, engine)
    for value in df.iloc[:, 0].dropna():
        text      = f"{field_name}={value}"
        embedding = get_embedding(text)
        texts.append(text)
        vectors.append(embedding)
        print(f"  ✔ {text}")

collection.insert([texts, vectors])
collection.flush()
print(f"\n✅ Inserted {len(texts)} enum vectors")

# ── step 6 : build index on enum collection ───────────────────────────────────
print("\n━━━ STEP 6: Build index on hospital_enum_metadata ━━━")
index_params = {
    "metric_type": "COSINE",
    "index_type":  "IVF_FLAT",
    "params":      {"nlist": 1024},
}
try:
    collection.create_index(field_name="vector", index_params=index_params)
    print("✅ Index created")
except Exception as e:
    print(f"ℹ️  Index may already exist: {e}")

# ── step 7 : load collections that have an index ─────────────────────────────
print("\n━━━ STEP 7: Load enum collection into memory ━━━")
enum_col = Collection("hospital_enum_metadata")
try:
    enum_col.load()
    print(f"✅ Loaded hospital_enum_metadata — {enum_col.num_entities} entities")
except Exception as e:
    print(f"❌ Could not load hospital_enum_metadata: {e}")

# ── step 8 : ingest column/KPI metadata into hospital_column_metadata ────────
print("\n━━━ STEP 8: Ingest column metadata into hospital_column_metadata ━━━")
col_collection = Collection("hospital_column_metadata")

col_texts   = []
col_vectors = []

# From KPI_CATALOG.csv
kpi_catalog = pd.read_csv(ROOT_DIR / "app" / "metadata" / "KPI_CATALOG.csv")
for _, row in kpi_catalog.iterrows():
    text = f"table={row['table_name']} column={row['column_name']} kpi={row['kpi_name']} agg={row['aggregation']}"
    col_texts.append(text)
    col_vectors.append(get_embedding(text))
    print(f"  ✔ {text}")

# From SCHEMA_REGISTRY.csv
schema_reg = pd.read_csv(ROOT_DIR / "app" / "metadata" / "SCHEMA_REGISTRY.csv")
for _, row in schema_reg.iterrows():
    text = f"table={row['table_name']} column={row['column_name']} type={row['data_type']}"
    col_texts.append(text)
    col_vectors.append(get_embedding(text))
    print(f"  ✔ {text}")

col_collection.insert([col_texts, col_vectors])
col_collection.flush()
print(f"\n✅ Inserted {len(col_texts)} column vectors")

# ── step 9 : build index on column collection ─────────────────────────────────
print("\n━━━ STEP 9: Build index on hospital_column_metadata ━━━")
try:
    col_collection.create_index(field_name="vector", index_params=index_params)
    print("✅ Index created")
except Exception as e:
    print(f"ℹ️  Index may already exist: {e}")

# ── step 10 : load all collections ────────────────────────────────────────────
print("\n━━━ STEP 10: Load all collections into memory ━━━")
for name in COLLECTION_NAMES:
    c = Collection(name)
    try:
        c.load()
        print(f"✅ Loaded {name} — {c.num_entities} entities")
    except Exception as e:
        print(f"❌ Could not load {name}: {e}")

print("\n🎉 Rebuild complete! Collections are ready.")
