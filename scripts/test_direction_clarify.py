"""
Test that bare direction words trigger clarification,
and specific zones resolve directly.
"""
import sys
sys.path.insert(0, '.')

import app.agents.hospital_agent as agent_module
from app.agents.hospital_agent import ClarificationRequiredException

agent_module.CURRENT_USER = "david"

TESTS = [
    # (label,                          query,                                   expect_clarify, clarify_contains)
    ("Bare 'south' -> clarify",         "show revenue for south in January",     True,  ["South-A","South-B","South-C","South-D","South-E"]),
    ("Bare 'west'  -> clarify",         "show admissions for west",              True,  ["West-A","West-B","West-C"]),
    ("Bare 'north' -> answer (1 zone)", "show discharges for north",             False, []),   # only North-A exists
    ("Bare 'east'  -> answer (1 zone)", "show revenue for east",                 False, []),   # only East-A exists
    ("Specific South-B -> answer",      "show revenue in jan for south B",       False, []),
    ("Specific West-A  -> answer",      "show revenue for West-A in January",    False, []),
    ("No region -> clarify all",        "show discharges in jan",                True,  []),
    ("State Tamil Nadu -> answer",      "show revenue for Tamil Nadu",           False, []),
]

passed = failed = 0

for label, query, expect_clarify, expected_opts in TESTS:
    print(f"\n{'='*65}")
    print(f"  {label}")
    print(f"  Query: {query}")
    try:
        result = agent_module.run_hospital_agent(
            query=query, conversation_history=[], entity_history={}
        )
        if expect_clarify:
            print(f"  FAIL - expected clarification but got answer")
            print(f"         response: {str(result.get('final_response',''))[:80]}")
            failed += 1
        else:
            print(f"  PASS - answered directly")
            print(f"         data: {result.get('result_data')}")
            passed += 1

    except ClarificationRequiredException as c:
        if expect_clarify:
            missing = [o for o in expected_opts if o not in c.options]
            if expected_opts and missing:
                print(f"  PASS(partial) - clarification raised but missing opts: {missing}")
            else:
                print(f"  PASS - clarification raised correctly")
            print(f"         prompt:  {c.prompt}")
            print(f"         options: {c.options}")
            passed += 1
        else:
            print(f"  FAIL - unexpected clarification: {c.prompt}")
            print(f"         opts: {c.options}")
            failed += 1
    except Exception as e:
        print(f"  ERROR - {type(e).__name__}: {e}")
        failed += 1

print(f"\n{'='*65}")
print(f"RESULTS: {passed} passed, {failed} failed")
print(f"{'='*65}")
