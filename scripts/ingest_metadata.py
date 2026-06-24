import sys
from pathlib import Path

# =====================================================
# Project Root
# =====================================================
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

# =====================================================
# Imports
# =====================================================
import pandas as pd
from sqlalchemy import create_engine
from pymilvus import connections, Collection
from app.config.embedding import get_embedding

# =====================================================
# PostgreSQL Connection
# =====================================================
DATABASE_URL = (
    "postgresql+psycopg2://hospital_user:hospital_pass@localhost:5433/hospital_db"
)

engine = create_engine(DATABASE_URL)

# =====================================================
# Milvus Connection
# =====================================================
connections.connect(
    alias="default",
    host="localhost",
    port="19530"
)

print("✅ Milvus Connected")

# =====================================================
# Collection
# =====================================================
collection = Collection("hospital_enum_metadata")

# =====================================================
# Fetch Enum Values
# =====================================================
queries = {
    "zone": "SELECT DISTINCT zone FROM hospitals",
    "state": "SELECT DISTINCT state FROM hospitals",
    "hospital": "SELECT DISTINCT hospital_name FROM hospitals",
    "department": "SELECT DISTINCT department FROM departments",
    "role": "SELECT DISTINCT role FROM users"
}

texts = []
vectors = []

for field_name, query in queries.items():

    df = pd.read_sql(query, engine)

    for value in df.iloc[:, 0].dropna():

        text = f"{field_name}={value}"

        embedding = get_embedding(text)

        texts.append(text)
        vectors.append(embedding)

        print(f"Processed: {text}")

# =====================================================
# Insert Into Milvus
# =====================================================
collection.insert([
    texts,
    vectors
])

collection.flush()

print(f"\n✅ Inserted {len(texts)} enum values")

# =====================================================
# Create Index
# =====================================================
try:

    collection.create_index(
        field_name="vector",
        index_params={
            "metric_type": "COSINE",
            "index_type": "IVF_FLAT",
            "params": {
                "nlist": 1024
            }
        }
    )

    print("✅ Index Created")

except Exception as e:

    print("ℹ️ Index already exists")
    print(e)

print("\n🎉 hospital_enum_metadata Ready")