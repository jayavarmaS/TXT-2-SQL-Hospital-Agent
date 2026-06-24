from app.tools.milvus_search import search_column

hit = search_column("discharges")

print(hit.entity.get("text"))
print(hit.score)