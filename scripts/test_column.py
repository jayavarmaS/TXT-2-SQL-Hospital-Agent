import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from app.tools.milvus_search import search_column

hit = search_column("discharges")

print("Match:", hit.entity.get("text"))
print("Score:", hit.score)