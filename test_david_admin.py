"""
Test queries for david (Admin role) - has full access to all hospitals/zones/states.
"""
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))

import app.agents.hospital_agent as agent_module
from app.agents.hospital_agent import ClarificationRequiredException
import json

agent_module.CURRENT_USER = "david"


def run_query(label: str, query: str):
    """Run a query, auto-answering clarification with option 1 if needed."""
    print("\n" + "=" * 80)
    print(f"TEST : {label}")
    print(f"USER : david (Admin)")
    print(f"QUERY: {query}")
    print("=" * 80)

    try:
        result = agent_module.run_hospital_agent(
            query=query,
            conversation_history=[],
            entity_history={},
        )

    except ClarificationRequiredException as c:
        print(f"\n⚠  Clarification needed: {c.prompt}")
        print("   Options:", c.options)
        print("   Auto-answering with option 1...")
        result = agent_module.run_hospital_agent(
            query=query,
            resume_state=c.state,
            clarification_answer="1",
            clarification_node=c.node,
        )

    print("\n── RESPONSE ──────────────────────────────────────")
    print(result["final_response"])
    print("\n── SQL ────────────────────────────────────────────")
    print(result.get("sql_query"))
    print("\n── DATA ───────────────────────────────────────────")
    print(json.dumps(result.get("result_data"), indent=2))


if __name__ == "__main__":

    # ── Test 1: Revenue for West-A zone (Apollo Mumbai) ─────────────────────
    run_query(
        "Revenue - West-A zone (Apollo Mumbai)",
        "Show total revenue for West-A zone in January",
    )

    # ── Test 2: Admissions for North-A zone (Apollo Delhi) ──────────────────
    run_query(
        "Admissions - North-A zone (Apollo Delhi)",
        "How many admissions were there in North-A zone?",
    )

    # ── Test 3: Specific hospital (Apollo Bangalore) ─────────────────────────
    run_query(
        "Discharges - Apollo Bangalore hospital",
        "What are the total discharges for Apollo Bangalore?",
    )

    # ── Test 4: Tamil Nadu state (South-A, South-B, South-C) ─────────────────
    run_query(
        "Revenue - Tamil Nadu state",
        "Show revenue for Tamil Nadu state",
    )

    print("\n" + "=" * 80)
    print("ALL TESTS COMPLETE")
    print("=" * 80)
