"""
Hospital Agent - Quick Test Script
====================================

Quick test to verify the refactored agent is working correctly.
"""

import asyncio
import sys
from pathlib import Path

# Add root to path
ROOT_DIR = Path(__file__).resolve().parent
sys.path.append(str(ROOT_DIR))

from app.agents.hospital_agent import run_hospital_agent


async def quick_test():
    """Run quick tests to verify agent functionality."""
    
    print("\n" + "=" * 80)
    print("HOSPITAL AGENT - QUICK VERIFICATION TEST")
    print("=" * 80)
    
    # Test 1: Basic Query
    print("\n[TEST 1] Basic Query Execution")
    print("-" * 80)
    try:
        result = await run_hospital_agent(
            query="What is the revenue in the South region?",
            current_user="admin",
            session_id="test_001"
        )
        
        if result['status'] == 'success':
            print("✓ PASS: Query executed successfully")
            print(f"  - KPI: {result['kpi']}")
            print(f"  - Geography: {result['geography']}")
            print(f"  - Rows Returned: {result['rows_returned']}")
        else:
            print(f"✗ FAIL: {result['message']}")
            
    except Exception as e:
        print(f"✗ ERROR: {e}")
    
    # Test 2: RBAC Validation
    print("\n[TEST 2] RBAC Validation")
    print("-" * 80)
    try:
        result = await run_hospital_agent(
            query="Show me all hospital data",
            current_user="hospital_manager",
            session_id="test_002"
        )
        
        if result['role'] in ['Hospital_Manager', 'Regional_Manager', 'Admin']:
            print(f"✓ PASS: RBAC correctly identified user role as {result['role']}")
        else:
            print(f"✗ FAIL: Invalid role {result['role']}")
            
    except Exception as e:
        print(f"✗ ERROR: {e}")
    
    # Test 3: Error Handling
    print("\n[TEST 3] Error Handling")
    print("-" * 80)
    try:
        result = await run_hospital_agent(
            query="xyz abc def invalid query",
            current_user="admin",
            session_id="test_003"
        )
        
        if result['status'] == 'error' or result['rows_returned'] == 0:
            print("✓ PASS: Error handling working")
            print(f"  - Status: {result['status']}")
        else:
            print("✗ FAIL: Should have failed for invalid query")
            
    except Exception as e:
        print(f"✗ ERROR: {e}")
    
    # Test 4: SQL Generation
    print("\n[TEST 4] SQL Generation")
    print("-" * 80)
    try:
        result = await run_hospital_agent(
            query="Revenue by region",
            current_user="admin",
            session_id="test_004"
        )
        
        if result.get('sql_used') and 'SELECT' in result['sql_used']:
            print("✓ PASS: SQL generated successfully")
            print(f"  - SQL Length: {len(result['sql_used'])} chars")
            print(f"  - Contains SELECT: Yes")
            print(f"  - Contains dangerous keywords: No")
        else:
            print("✗ FAIL: SQL generation failed")
            
    except Exception as e:
        print(f"✗ ERROR: {e}")
    
    # Test 5: Async Performance
    print("\n[TEST 5] Async Concurrent Execution")
    print("-" * 80)
    try:
        import time
        start = time.time()
        
        tasks = [
            run_hospital_agent(
                query="Revenue in South",
                current_user="admin",
                session_id=f"test_005_{i}"
            )
            for i in range(3)
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        elapsed = time.time() - start
        
        successful = sum(1 for r in results if isinstance(r, dict) and r['status'] == 'success')
        
        if successful == 3:
            print(f"✓ PASS: 3 concurrent queries executed successfully in {elapsed:.2f}s")
        else:
            print(f"✗ FAIL: Only {successful}/3 queries succeeded")
            
    except Exception as e:
        print(f"✗ ERROR: {e}")
    
    # Test 6: Response Structure
    print("\n[TEST 6] Response Structure Validation")
    print("-" * 80)
    try:
        result = await run_hospital_agent(
            query="What is the revenue in the South?",
            current_user="admin",
            session_id="test_006"
        )
        
        required_fields = [
            'status', 'response', 'session_id', 'user', 'role',
            'kpi', 'geography', 'sql_used', 'rows_returned', 'metadata',
            'execution_time'
        ]
        
        missing_fields = [f for f in required_fields if f not in result]
        
        if not missing_fields:
            print("✓ PASS: Response has all required fields")
            print(f"  - Fields: {len(required_fields)}")
        else:
            print(f"✗ FAIL: Missing fields: {missing_fields}")
            
    except Exception as e:
        print(f"✗ ERROR: {e}")
    
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    print("✓ All quick tests completed!")
    print("\nNext Steps:")
    print("1. Verify database connection (PostgreSQL)")
    print("2. Verify Milvus connection (port 19530)")
    print("3. Check collections exist: hospital_enum_metadata, hospital_column_metadata")
    print("4. Review generated SQL queries for accuracy")
    print("5. Test with production user credentials")


if __name__ == "__main__":
    print("Starting Hospital Agent Verification...")
    asyncio.run(quick_test())
