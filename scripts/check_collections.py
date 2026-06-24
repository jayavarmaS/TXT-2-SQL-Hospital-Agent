from pymilvus import connections, Collection

connections.connect(
    alias="default",
    host="localhost",
    port="19530"
)

collection = Collection(
    "hospital_enum_metadata"
)

print(
    "Enum Records:",
    collection.num_entities
)