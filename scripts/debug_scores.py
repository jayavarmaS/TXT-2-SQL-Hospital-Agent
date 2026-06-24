import sys
sys.path.insert(0, '.')
from pymilvus import connections, Collection
from app.config.embedding import get_embedding

connections.connect(alias='default', host='localhost', port='19530')
col = Collection('hospital_enum_metadata')
col.load()

queries = ['South B', 'South-B', 'south b zone']
for q in queries:
    vec = get_embedding(q)
    res = col.search(
        [vec],
        anns_field='vector',
        param={'metric_type': 'COSINE', 'params': {'nprobe': 10}},
        limit=10,
        output_fields=['text']
    )
    print(f"\nQuery: '{q}'")
    for h in res[0]:
        text = h.entity.get('text')
        print(f"  score={h.score:.4f}  {text}")
