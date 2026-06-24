"""Verify the pre-check logic works for all South-X zone queries."""
import sys
sys.path.insert(0, '.')

from pymilvus import connections, Collection
from app.config.embedding import get_embedding

connections.connect(alias='default', host='localhost', port='19530')
col = Collection('hospital_enum_metadata')
col.load()

def _norm(s):
    return s.lower().replace("-", "").replace(" ", "").strip()

test_cases = [
    "South B",
    "south-b",
    "South-B",
    "South A",
    "south a",
    "West A",
    "West-A",
    "North A",
    "East A",
    "West C",
    "Tamil Nadu",
    "Apollo Bangalore",
]

print(f"{'Query':<22} {'Top Match':<25} {'Score':>6}  {'2nd Score':>9}  {'Gap':>6}  {'Pre-check result'}")
print("-" * 100)

for query in test_cases:
    user_norm = _norm(query)
    vec = get_embedding(query)
    res = col.search(
        [vec], anns_field='vector',
        param={'metric_type': 'COSINE', 'params': {'nprobe': 10}},
        limit=5, output_fields=['text']
    )
    hits = res[0]
    top_text  = hits[0].entity.get('text')
    top_value = top_text.split('=', 1)[-1]
    top_score = hits[0].score
    sec_score = hits[1].score if len(hits) > 1 else 0
    gap       = top_score - sec_score

    # Apply same pre-check as agent
    if _norm(top_value) == user_norm:
        result = "AUTO (exact match)"
    elif top_score >= 0.80 and gap >= 0.04:
        result = f"AUTO (score={top_score:.3f}, gap={gap:.3f})"
    else:
        result = f"→ LLM (score={top_score:.3f}, gap={gap:.3f})"

    print(f"{query:<22} {top_text:<25} {top_score:>6.4f}  {sec_score:>9.4f}  {gap:>6.4f}  {result}")
