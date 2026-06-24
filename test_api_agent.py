"""
Quick test script to verify the modified Hospital Agent works with clarifications.
"""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))

from app.agents.hospital_agent import (
    run_hospital_agent,
    ClarificationRequiredException,
)
import app.agents.hospital_agent as agent_module

def test_clarification_flow():
    """Test that clarification exceptions work correctly."""
    
    # Set user
    agent_module.CURRENT_USER = "jai"
    
    print("=" * 80)
    print("TEST: Clarification Flow")
    print("=" * 80)
    
    # Query without geography should raise clarification
    try:
        output = run_hospital_agent(
            query="show revenue",
            conversation_history=[],
            entity_history={},
        )
        print("❌ FAIL: Should have raised ClarificationRequiredException")
        
    except ClarificationRequiredException as clarification:
        print("✅ PASS: ClarificationRequiredException raised")
        print(f"   Prompt: {clarification.prompt}")
        print(f"   Options: {len(clarification.options)} choices")
        print(f"   Node: {clarification.node}")
        
        # Simulate user selecting option 1
        print("\n🤖 Simulating user selection: 1")
        
        try:
            output = run_hospital_agent(
                query="show revenue",
                resume_state=clarification.state,
                clarification_answer="1",
                clarification_node=clarification.node,
            )
            print("✅ PASS: Agent resumed successfully")
            print(f"   Response: {output['final_response'][:100]}...")
            
        except ClarificationRequiredException as clarification2:
            print("🤔 Additional clarification needed (expected for KPI)")
            print(f"   Prompt: {clarification2.prompt}")
            print(f"   Options: {len(clarification2.options)} choices")
            
            # Resume again
            print("\n🤖 Simulating user selection: 1")
            
            output = run_hospital_agent(
                query="show revenue",
                resume_state=clarification2.state,
                clarification_answer="1",
                clarification_node=clarification2.node,
            )
            print("✅ PASS: Agent completed after second clarification")
            print(f"   Response: {output['final_response'][:100]}...")
        
        except Exception as e:
            print(f"❌ FAIL: Error during resume: {e}")
            import traceback
            traceback.print_exc()
    
    except Exception as e:
        print(f"❌ FAIL: Unexpected error: {e}")
        import traceback
        traceback.print_exc()


def test_complete_query():
    """Test query with all entities specified (no clarification needed)."""
    
    agent_module.CURRENT_USER = "jai"
    
    print("\n" + "=" * 80)
    print("TEST: Complete Query (No Clarification)")
    print("=" * 80)
    
    try:
        output = run_hospital_agent(
            query="total revenue for Apollo Chennai in Jan",
            conversation_history=[],
            entity_history={},
        )
        print("✅ PASS: Query executed without clarification")
        print(f"   Response: {output['final_response'][:100]}...")
        
    except ClarificationRequiredException:
        print("⚠️  Unexpected: Clarification raised for complete query")
    
    except Exception as e:
        print(f"❌ FAIL: Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    print("🧪 Testing Modified Hospital Agent\n")
    
    test_clarification_flow()
    test_complete_query()
    
    print("\n" + "=" * 80)
    print("✅ All tests completed")
    print("=" * 80)
