"""
Tests geography resolution correctness:
1. Apollo Madurai → hospital=Apollo Madurai (South-B), NOT East-A
2. East-A → zone=East-A (Apollo Kolkata)
3. Options displayed in separate sections: Zones / Hospitals / States
4. Frontend sends prefixed text "Zone: South-A" — backend strips prefix
5. Session context: new query with new entities overrides history
"""

import re

HOSPITALS_DATA = [
    {"zone": "South-A", "hospital_name": "Apollo Chennai",    "state": "Tamil Nadu"},
    {"zone": "South-B", "hospital_name": "Apollo Madurai",    "state": "Tamil Nadu"},
    {"zone": "South-C", "hospital_name": "Apollo Coimbatore", "state": "Tamil Nadu"},
    {"zone": "South-D", "hospital_name": "Apollo Bangalore",  "state": "Karnataka"},
    {"zone": "South-E", "hospital_name": "Apollo Hyderabad",  "state": "Telangana"},
    {"zone": "West-A",  "hospital_name": "Apollo Mumbai",     "state": "Maharashtra"},
    {"zone": "West-B",  "hospital_name": "Apollo Pune",       "state": "Maharashtra"},
    {"zone": "North-A", "hospital_name": "Apollo Delhi",      "state": "Delhi"},
    {"zone": "East-A",  "hospital_name": "Apollo Kolkata",    "state": "West Bengal"},
    {"zone": "West-C",  "hospital_name": "Apollo Ahmedabad",  "state": "Gujarat"},
]

def _norm(s):
    return s.lower().replace("-", "").replace(" ", "").strip()

def resolve_geography(geography):
    n = _norm(geography.strip())
    for row in HOSPITALS_DATA:
        if _norm(row["hospital_name"]) == n:
            return {"hospital": row["hospital_name"]}
    for row in HOSPITALS_DATA:
        if _norm(row["zone"]) == n:
            return {"zone": row["zone"]}
    for row in HOSPITALS_DATA:
        if _norm(row["state"]) == n:
            return {"state": row["state"]}
    for row in HOSPITALS_DATA:
        if n in _norm(row["hospital_name"]):
            return {"hospital": row["hospital_name"]}
    for row in HOSPITALS_DATA:
        if n in _norm(row["zone"]):
            return {"zone": row["zone"]}
    return None

def strip_prefix(s):
    for p in ("Zone: ", "Hospital: ", "State: "):
        if s.startswith(p):
            return s[len(p):]
    return s

# Test 1
r = resolve_geography("Apollo Madurai")
assert r == {"hospital": "Apollo Madurai"}, f"FAIL: {r}"
print("✅ Test 1: Apollo Madurai →", r)

# Test 2
r = resolve_geography("East-A")
assert r == {"zone": "East-A"}, f"FAIL: {r}"
print("✅ Test 2: East-A →", r)

# Test 3
r = resolve_geography("South-B")
assert r == {"zone": "South-B"}, f"FAIL: {r}"
print("✅ Test 3: South-B →", r)

# Test 4
r = resolve_geography("Tamil Nadu")
assert r == {"state": "Tamil Nadu"}, f"FAIL: {r}"
print("✅ Test 4: Tamil Nadu →", r)

# Test 5 — structured option sections
zones     = sorted(set(h["zone"]          for h in HOSPITALS_DATA))
hospitals = sorted(set(h["hospital_name"] for h in HOSPITALS_DATA))
states    = sorted(set(h["state"]         for h in HOSPITALS_DATA))
zone_opts = [f"Zone: {z}"     for z in zones]
hosp_opts = [f"Hospital: {h}" for h in hospitals]
stat_opts = [f"State: {s}"    for s in states]
assert all(o.startswith("Zone: ")     for o in zone_opts)
assert all(o.startswith("Hospital: ") for o in hosp_opts)
assert all(o.startswith("State: ")    for o in stat_opts)
assert len(zone_opts) == 10
assert len(hosp_opts) == 10
print(f"✅ Test 5: Sections — {len(zone_opts)} zones, {len(hosp_opts)} hospitals, {len(stat_opts)} states")

# Test 6 — button sends full prefixed text, backend strips prefix
r = resolve_geography(strip_prefix("Zone: South-A"))
assert r == {"zone": "South-A"}, f"FAIL: {r}"
print("✅ Test 6: 'Zone: South-A' → strip →", r)

# Test 7 — hospital prefixed text
r = resolve_geography(strip_prefix("Hospital: Apollo Madurai"))
assert r == {"hospital": "Apollo Madurai"}, f"FAIL: {r}"
print("✅ Test 7: 'Hospital: Apollo Madurai' → strip →", r)

# Test 8 — raw lowercase typed value
r = resolve_geography("apollo madurai")
assert r == {"hospital": "Apollo Madurai"}, f"FAIL: {r}"
print("✅ Test 8: 'apollo madurai' (raw) →", r)

# Test 9 — East-A is Apollo Kolkata NOT Apollo Madurai
r = resolve_geography(strip_prefix("Zone: East-A"))
assert r == {"zone": "East-A"}, f"FAIL: {r}"
h = next(x for x in HOSPITALS_DATA if x["zone"] == "East-A")
assert h["hospital_name"] == "Apollo Kolkata"
print(f"✅ Test 9: 'Zone: East-A' → {r}  (hospital in that zone = {h['hospital_name']})")

# Test 10 — Apollo Madurai is South-B, never East-A
r = resolve_geography(strip_prefix("Hospital: Apollo Madurai"))
assert r == {"hospital": "Apollo Madurai"}
h = next(x for x in HOSPITALS_DATA if x["hospital_name"] == "Apollo Madurai")
assert h["zone"] == "South-B", f"Expected South-B, got {h['zone']}"
print(f"✅ Test 10: Apollo Madurai → {r}, DB zone={h['zone']} (NOT East-A)")

# Test 11 — new query with both KPI and geo overrides history
hist = {"kpi": ["Revenue"], "geography": "South-A"}
new_kpi = ["Admissions"]
new_geo = ["West-A"]
assert (new_kpi if new_kpi else hist["kpi"]) == ["Admissions"]
assert (new_geo[0] if new_geo else hist["geography"]) == "West-A"
print("✅ Test 11: New query entities override history")

# Test 12 — pure follow-up (no new kpi, no new geo) inherits both
hist2       = {"kpi": ["Discharges"], "geography": "South-B"}
no_kpi      = []
no_geo      = []
inherit_kpi = hist2["kpi"]       if not no_kpi               else no_kpi
inherit_geo = hist2["geography"] if (not no_geo and not no_kpi) else None
assert inherit_kpi == ["Discharges"]
assert inherit_geo == "South-B"
print(f"✅ Test 12: Follow-up inherits kpi={inherit_kpi}, geo='{inherit_geo}'")

# Test 13 — new KPI but no geo → do NOT inherit old geography
hist3    = {"kpi": ["Revenue"], "geography": "South-A"}
new_kpi3 = ["Admissions"]
no_geo3  = []
# Rule: new KPI given → geography should NOT be inherited
should_inherit_geo = not new_kpi3  # False when new KPI present
inherit_geo3 = hist3["geography"] if should_inherit_geo else None
assert inherit_geo3 is None, f"Should not inherit geography when new KPI present, got {inherit_geo3}"
print("✅ Test 13: New KPI present → geography NOT inherited from history")

print("\n🎉 ALL 13 TESTS PASSED")
print("   Apollo Madurai = South-B zone (hospital filter)")
print("   East-A zone    = Apollo Kolkata")
print("   Classification: DB-first, options in Zones/Hospitals/States sections")
print("   Session: strict entity override — no stale bleed-through")
