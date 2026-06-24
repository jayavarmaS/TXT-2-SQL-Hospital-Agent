from pymilvus import (
    connections,
    FieldSchema,
    CollectionSchema,
    DataType,
    Collection,
    utility
)

connections.connect(
    alias="default",
    host="localhost",
    port="19530"
)

DIMENSION = 3072

fields = [
    FieldSchema(
        name="id",
        dtype=DataType.INT64,
        is_primary=True,
        auto_id=True
    ),

    FieldSchema(
        name="text",
        dtype=DataType.VARCHAR,
        max_length=1000
    ),

    FieldSchema(
        name="vector",
        dtype=DataType.FLOAT_VECTOR,
        dim=DIMENSION
    )
]

schema = CollectionSchema(
    fields=fields,
    description="Hospital Metadata Collection"
)

collections = [
    "hospital_enum_metadata",
    "hospital_column_metadata"
]

for collection_name in collections:

    if utility.has_collection(collection_name):
        print(f"{collection_name} already exists")
        continue

    Collection(
        name=collection_name,
        schema=schema
    )

    print(f"✅ Created {collection_name}")

print("🎉 Collections Ready")