from pymilvus import connections, Collection

connections.connect(
    alias="default",
    host="localhost",
    port="19530"
)

collection = Collection(
    "hospital_column_metadata"
)

index_params = {
    "metric_type": "COSINE",
    "index_type": "IVF_FLAT",
    "params": {
        "nlist": 1024
    }
}

collection.create_index(
    field_name="vector",
    index_params=index_params
)

print("✅ Index Created")