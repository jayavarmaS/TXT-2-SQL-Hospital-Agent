from pymilvus import connections, Collection
from app.config.embedding import get_embedding

connections.connect(
    alias="default",
    host="localhost",
    port="19530"
)

ENUM_THRESHOLD = 0.85
COLUMN_THRESHOLD = 0.75


def search_enum(query: str, top_k: int = 3):

    collection = Collection(
        "hospital_enum_metadata"
    )

    collection.load()

    vector = get_embedding(query)

    results = collection.search(
        data=[vector],
        anns_field="vector",
        limit=top_k,
        param={
            "metric_type": "COSINE",
            "params": {"nprobe": 10}
        },
        output_fields=["text"]
    )

    return results[0]


def search_column(query: str, top_k: int = 3):

    collection = Collection(
        "hospital_column_metadata"
    )

    collection.load()

    vector = get_embedding(query)

    results = collection.search(
        data=[vector],
        anns_field="vector",
        limit=top_k,
        param={
            "metric_type": "COSINE",
            "params": {"nprobe": 10}
        },
        output_fields=["text"]
    )

    return results[0]