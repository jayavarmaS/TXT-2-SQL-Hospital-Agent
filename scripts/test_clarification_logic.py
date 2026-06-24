"""
Directly test the filter_resolution_node without going through LLM.
Verifies:
  - geography provided  → NO clarification raised
  - geography missing   → ClarificationRequiredException raised with correct options
"""
import sys
sys.path.insert(0, '.')

from app.agents.hospital_agent import (
    filter_resolution_node,
    ClarificationRequiredException,
    HospitalState,
)

BASE_STATE: HospitalState = {
    "user_query": "",
    "current_user": "david",
    "conversation_history": [],
    "entity_history": {},
    "rephrased_query": None,
    "kpi": "Revenue",
    "geography": None,
    "hospital": None,
    "department": None,
    "time_period": None,
    "resolved_filters": {"month": "Jan"},
    "granularity": None,
    "selected_tables": [],
    "user_role": None,
    "rbac_filters": {},
    "sql_query": None,
    "validated_sql": None,
    "result": None,
    "final_response": None,
    "clarification_needed": False,
    "clarification_context": None,
    "resume_from_node": None,
    "pending_hits": None,
    "workflow_complete": False,
}

PASS = 0
FAIL = 0

def run(label, geography):
    global PASS, FAIL
    state = {**BASE_STATE, "geography": geography}
    try:
        result = filter_resolution_node(state)
        if geography:
            print(f"  ✅ PASS  | {label} → resolved: {result['resolved_filters']}")
            PASS += 1
        else:
            print(f"  ❌ FAIL  | {label} → expected clarification but got resolved: {result['resolved_filters']}")
            FAIL += 1
    except ClarificationRequiredException as c:
        if geography:
            print(f"  ❌ FAIL  | {label} → unexpected clarification: {c.prompt}")
            FAIL += 1
        else:
            print(f"  ✅ PASS  | {label} → clarification raised: '{c.prompt}'")
            print(f"           opts sample: {c.options[:5]}")
            PASS += 1
    except Exception as e:
        print(f"  ⚠️  ERROR | {label} → {type(e).__name__}: {e}")
        FAIL += 1

print("\n── Region PROVIDED — must resolve directly, no clarification ──────────")
run("South-B zone",        "South-B")
run("south b (space)",     "South B")
run("south-b (lowercase)", "south-b")
run("North-A zone",        "North-A")
run("West A zone",         "West A")
run("East-A zone",         "East-A")
run("Tamil Nadu state",    "Tamil Nadu")
run("Apollo Bangalore",    "Apollo Bangalore")
run("Maharashtra state",   "Maharashtra")

print("\n── Region MISSING — must raise clarification ───────────────────────────")
run("no geography at all", None)

print(f"\n── Result: {PASS} passed, {FAIL} failed ─────────────────────────────────")
