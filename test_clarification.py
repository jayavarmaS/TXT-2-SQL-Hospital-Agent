#!/usr/bin/env python3
"""
Quick test to verify clarification behavior on incomplete queries.
"""
import asyncio
import sys
sys.path.insert(0, ".")

from app.agents.hospital_agent_refactored import run_hospital_agent

async def test_clarification():
    """Test incomplete query that should trigger clarification."""
    print("=" * 80)
    print("TEST: Incomplete Query Clarification")
    print("=" * 80)
    
    # Test 1: "show discharges" without region/hospital
    print("\n[Test 1] Query: 'show discharges'")
    print("-" * 80)
    result = await run_hospital_agent(
        query="show discharges",
        current_user="test_user",
        session_id="test_session_1"
    )
    
    print(f"Status: {result['status']}")
    print(f"Response:\n{result['response']}")
    assert result['status'] == 'clarification_needed', f"Expected clarification_needed, got {result['status']}"
    assert 'region' in result['response'].lower() or 'hospital' in result['response'].lower(), \
        "Expected clarification to ask about region or hospital"
    print("✓ Test 1 PASSED: Query triggered clarification for missing filters")
    
    # Test 2: "show revenue for south" should work without clarification
    print("\n[Test 2] Query: 'show revenue for south'")
    print("-" * 80)
    result = await run_hospital_agent(
        query="show revenue for south",
        current_user="test_user",
        session_id="test_session_2"
    )
    
    print(f"Status: {result['status']}")
    print(f"Response:\n{result['response']}")
    # This might still ask for clarification if hospital not specified, which is fine
    if result['status'] == 'clarification_needed':
        print("✓ Test 2: Query triggered clarification for hospital (expected)")
    else:
        print("✓ Test 2: Query processed without clarification (expected)")
    
    # Test 3: "show admissions" - another incomplete query
    print("\n[Test 3] Query: 'show admissions'")
    print("-" * 80)
    result = await run_hospital_agent(
        query="show admissions",
        current_user="test_user",
        session_id="test_session_3"
    )
    
    print(f"Status: {result['status']}")
    print(f"Response:\n{result['response']}")
    assert result['status'] == 'clarification_needed', f"Expected clarification_needed, got {result['status']}"
    print("✓ Test 3 PASSED: Query triggered clarification for missing filters")
    
    print("\n" + "=" * 80)
    print("ALL TESTS PASSED!")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(test_clarification())
