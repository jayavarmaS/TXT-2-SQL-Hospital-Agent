"""
Test multi-turn session: KPI should carry over from turn 1 to turn 2.
Reproduces the exact bug: "revenue for south-C" then "north" should
return REVENUE for North-A, not admissions.
"""
import sys, json
sys.path.insert(0, '.')

import app.agents.hospital_agent as agent_module
from app.agents.hospital_agent import ClarificationRequiredException

agent_module.CURRENT_USER = "david"

print("=" * 65)
print("TURN 1: revenue for south-C")
print("=" * 65)

result1 = agent_module.run_hospital_agent(
    query="revenue for south-C",
    conversation_history=[],
    entity_history={},
)

print(f"  KPI resolved : {result1['entity_history'].get('kpi')}")
print(f"  Geography    : {result1['entity_history'].get('resolved_geography')}")
print(f"  Data         : {result1.get('result_data')}")
print(f"  Response     : {result1['final_response'][:80]}")

# Simulate what the session stores after turn 1
conv_history  = result1["conversation_history"]
entity_history = result1["entity_history"]

print()
print("=" * 65)
print("TURN 2: 'north' only (no KPI given)")
print("Expected: revenue for North-A  (KPI inherited from turn 1)")
print("=" * 65)

try:
    result2 = agent_module.run_hospital_agent(
        query="north",
        conversation_history=conv_history,
        entity_history=entity_history,
    )
    kpi_used = result2["entity_history"].get("kpi")
    geo_used = result2["entity_history"].get("resolved_geography")
    data     = result2.get("result_data")

    if kpi_used and kpi_used.lower() == "revenue":
        print(f"  PASS - KPI correctly inherited: {kpi_used}")
    else:
        print(f"  FAIL - KPI wrong: expected 'Revenue' got '{kpi_used}'")

    print(f"  Geography    : {geo_used}")
    print(f"  Data         : {data}")
    print(f"  Response     : {result2['final_response'][:100]}")

except ClarificationRequiredException as c:
    print(f"  CLARIFY - {c.prompt} | opts: {c.options[:3]}")
except Exception as e:
    print(f"  ERROR - {type(e).__name__}: {e}")
