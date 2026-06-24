import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from app.tools.milvus_search import search_enum, search_column

print("\n" + "=" * 80)
print("ENUM SEARCH")
print("=" * 80)

results = search_enum("South")

for hit in results[0]:
    print(
        hit.entity.get("text"),
        "Score:",
        hit.score
    )

print("\n" + "=" * 80)
print("COLUMN SEARCH")
print("=" * 80)

results = search_column("Revenue")

for hit in results[0]:
    print(
        hit.entity.get("text"),
        "Score:",
        hit.score
    )