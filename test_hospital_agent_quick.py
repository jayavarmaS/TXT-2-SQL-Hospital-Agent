"""
Quick Test Script for Hospital Agent
Run this to test the refactored hospital agent immediately!
"""

import asyncio
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))

from app.agents.hospital_agent import run_hospital_agent


async def main():
    print("\n" + "="*80)
    print("[HOSPITAL ANALYTICS AGENT] QUICK TEST")
    print("="*80)
    
    # Test Query
    test_queries = [
        {
            "name": "Simple Revenue Query",
            "query": "What is the total revenue for the South region in January?",
            "user": "admin"
        },
        {
            "name": "Admissions Query",
            "query": "How many admissions were there for the North region in February?",
            "user": "admin"
        },
    ]
    
    for test in test_queries:
        print(f"\n{'-'*80}")
        print(f"TEST: {test['name']}")
        print(f"Query: {test['query']}")
        print(f"User: {test['user']}")
        print(f"{'-'*80}\n")
        
        try:
            result = await run_hospital_agent(
                query=test["query"],
                current_user=test["user"],
                session_id=test["name"].replace(" ", "_").lower()
            )
            
            if result["success"]:
                print("SUCCESS!\n")
                print(result["response"])
            else:
                print("FAILED!\n")
                print(result["response"])
        
        except Exception as e:
            print(f"ERROR: {str(e)}\n")
            import traceback
            traceback.print_exc()
    
    print("\n" + "="*80)
    print("TEST COMPLETE")
    print("="*80 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
