"""Full end-to-end agent test — bypasses API server."""
import sys
sys.path.insert(0, '.')

import app.agents.hospital_agent as agent_module
from app.agents.hospital_agent import ClarificationRequiredException

agent_module.CURRENT_USER = "david"

TESTS = [
    # (label, query, expect_clarification)
    ("Region given  - South-B discharges Jan",  "show discharges in jan for south B", False),
    ("Region given  - West-A revenue Jan",       "show revenue for West-A in January",  False),
    ("Region given  - North-A admissions",       "admissions for North-A zone",         False),
    ("Region MISSING - discharges Jan",          "show discharges in jan",              True),
]

passed = 0
failed = 0

for label, query, expect_clarify in TESTS:
    print(f"\n{'='*70}")
    print(f"TEST : {label}")
    print(f"QUERY: {query}")
    print(f"{'='*70}")
    try:
        result = agent_module.run_hospital_agent(
            query=query,
            conversation_history=[],
            entity_history={},
        )
        if expect_clarify:
            print(f"FAIL - expected clarification but got answer")
            failed += 1
        else:
            print(f"PASS")
            print(f"  SQL:  {result.get('sql_query')}")
            print(f"  DATA: {result.get('result_data')}")
            print(f"  RESP: {result.get('final_response','')[:100]}")
            passed += 1

    except ClarificationRequiredException as c:
        if expect_clarify:
            print(f"PASS - clarification raised correctly")
            print(f"  prompt: {c.prompt}")
            print(f"  opts:   {c.options[:4]}")
            passed += 1
        else:
            print(f"FAIL - unexpected clarification: {c.prompt}")
            failed += 1

    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}")
        failed += 1

print(f"\n{'='*70}")
print(f"RESULTS: {passed} passed, {failed} failed")
print(f"{'='*70}")
