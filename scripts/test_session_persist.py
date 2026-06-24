"""
Reproduces the exact bug:
  Turn 1: "show revenue for the south"  → clarification (5 zones)
  Turn 1b: user picks South-C           → revenue answer + session_id returned
  Turn 2: "north"                        → must return REVENUE for North-A
                                           NOT admissions
"""
import sys, json, requests
sys.path.insert(0, '.')

BASE = "http://localhost:8001"

def post(endpoint, body):
    r = requests.post(f"{BASE}{endpoint}", json=body, timeout=120)
    r.raise_for_status()
    return r.json()

print("=" * 65)
print("TURN 1 — 'show revenue for the south'")
print("=" * 65)

r1 = post("/query", {"query": "show revenue for the south", "username": "david"})
print(f"  clarification_required : {r1['clarification_required']}")
assert r1["clarification_required"], "Expected clarification for bare 'south'"
print(f"  prompt  : {r1['prompt']}")
print(f"  options : {r1['options']}")
session_id = r1["session_id"]
print(f"  session : {session_id}")

# Pick option 3 = South-C (matches the bug scenario)
option_chosen = 3
print(f"\n  Picking option {option_chosen}: {r1['options'][option_chosen-1]}")

print()
print("=" * 65)
print("TURN 1b — clarify (pick South-C)")
print("=" * 65)

r1b = post("/clarify", {"session_id": session_id, "answer": str(option_chosen)})
print(f"  clarification_required : {r1b['clarification_required']}")
assert not r1b["clarification_required"], "Should be answered after clarification"
print(f"  response   : {r1b['final_response'][:80]}")
print(f"  data       : {r1b['result_data']}")
conv_session_id = r1b.get("session_id")
print(f"  session_id : {conv_session_id}  <- must NOT be None")
assert conv_session_id is not None, "session_id must be returned after clarify!"

# Check entity_history contains kpi
entity_hist = r1b.get("entity_history", {})
print(f"  entity_history kpi : {entity_hist.get('kpi')}")
assert entity_hist.get("kpi"), "entity_history must contain kpi after clarify"

print()
print("=" * 65)
print("TURN 2 — 'north' only (no KPI)")
print(f"  Using session_id: {conv_session_id}")
print("  Expected: REVENUE for North-A")
print("=" * 65)

r2 = post("/query", {"query": "north", "username": "david", "session_id": conv_session_id})
print(f"  clarification_required : {r2['clarification_required']}")

if r2.get("clarification_required"):
    print(f"  CLARIFY: {r2['prompt']} | opts: {r2['options'][:3]}")
    print("  FAIL — should have answered directly with Revenue")
else:
    eh = r2.get("entity_history", {})
    kpi_used = eh.get("kpi", "").lower()
    data     = r2.get("result_data")
    print(f"  kpi used   : {eh.get('kpi')}")
    print(f"  geography  : {eh.get('resolved_geography')}")
    print(f"  data       : {data}")
    print(f"  response   : {r2['final_response'][:100]}")

    if kpi_used == "revenue":
        print("\n  PASS — Revenue correctly inherited across turns")
    else:
        print(f"\n  FAIL — Expected 'revenue' but got '{kpi_used}'")
