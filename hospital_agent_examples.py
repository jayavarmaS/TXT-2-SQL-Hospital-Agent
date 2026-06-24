"""
Hospital Agent Usage Examples
===============================

This file demonstrates various ways to use the refactored Hospital Agent
with Supervisor Agent architecture and LLM-driven decision making.
"""

import asyncio
from datetime import datetime
from app.agents.hospital_agent import run_hospital_agent


# =====================================================
# EXAMPLE 1: Basic Query
# =====================================================

async def example_basic_query():
    """Execute a simple hospital analytics query."""
    print("\n" + "=" * 80)
    print("EXAMPLE 1: Basic Query")
    print("=" * 80)
    
    result = await run_hospital_agent(
        query="What is the revenue in the South region?",
        current_user="admin",
        session_id=f"session_{datetime.now().timestamp()}"
    )
    
    print(f"Status: {result['status']}")
    print(f"Response:\n{result['response']}")
    if result.get('sql_used'):
        print(f"\nGenerated SQL:\n{result['sql_used']}")
    
    return result


# =====================================================
# EXAMPLE 2: Query with Multiple Filters
# =====================================================

async def example_multi_filter_query():
    """Query with geography and KPI filters."""
    print("\n" + "=" * 80)
    print("EXAMPLE 2: Query with Multiple Filters")
    print("=" * 80)
    
    result = await run_hospital_agent(
        query="What are the total admissions in the North region for Pediatrics department?",
        current_user="regional_manager",
        session_id=f"session_{datetime.now().timestamp()}"
    )
    
    print(f"Status: {result['status']}")
    print(f"KPI Resolved: {result['kpi']}")
    print(f"Geography Resolved: {result['geography']}")
    print(f"Response:\n{result['response']}")
    
    return result


# =====================================================
# EXAMPLE 3: Role-Based Access Control
# =====================================================

async def example_rbac_query():
    """Query with RBAC restrictions."""
    print("\n" + "=" * 80)
    print("EXAMPLE 3: Role-Based Access Control")
    print("=" * 80)
    
    # Hospital Manager - restricted to their hospital
    result = await run_hospital_agent(
        query="Show me the occupancy rate for my hospital this month",
        current_user="hospital_manager_south",
        session_id=f"session_{datetime.now().timestamp()}"
    )
    
    print(f"Status: {result['status']}")
    print(f"User Role: {result['role']}")
    print(f"Response:\n{result['response']}")
    
    return result


# =====================================================
# EXAMPLE 4: Error Handling
# =====================================================

async def example_error_handling():
    """Demonstrate error handling."""
    print("\n" + "=" * 80)
    print("EXAMPLE 4: Error Handling")
    print("=" * 80)
    
    # Invalid query
    result = await run_hospital_agent(
        query="Invalid query with no recognizable KPI or geography",
        current_user="admin",
        session_id=f"session_{datetime.now().timestamp()}"
    )
    
    if result['status'] == 'error':
        print(f"Error Status: {result['status']}")
        print(f"Error Message: {result['message']}")
    else:
        print(f"Response:\n{result['response']}")
    
    return result


# =====================================================
# EXAMPLE 5: Different User Roles
# =====================================================

async def example_different_roles():
    """Compare responses for different user roles."""
    print("\n" + "=" * 80)
    print("EXAMPLE 5: Different User Roles")
    print("=" * 80)
    
    roles = [
        ("admin", "What is the total revenue across all regions?"),
        ("regional_manager", "What is the revenue in my region?"),
        ("hospital_manager", "What is the revenue in my hospital?")
    ]
    
    for user, query in roles:
        print(f"\n--- User: {user} ---")
        result = await run_hospital_agent(
            query=query,
            current_user=user,
            session_id=f"session_{datetime.now().timestamp()}"
        )
        
        print(f"Role: {result['role']}")
        print(f"Response:\n{result['response']}")
        print()


# =====================================================
# EXAMPLE 6: Performance Metrics
# =====================================================

async def example_performance():
    """Track execution performance."""
    print("\n" + "=" * 80)
    print("EXAMPLE 6: Performance Metrics")
    print("=" * 80)
    
    import time
    
    queries = [
        "What is the revenue in the South region?",
        "How many admissions in the North?",
        "What is the occupancy rate in the East?"
    ]
    
    execution_times = []
    
    for query in queries:
        start = time.time()
        
        result = await run_hospital_agent(
            query=query,
            current_user="admin",
            session_id=f"session_{datetime.now().timestamp()}"
        )
        
        execution_time = time.time() - start
        execution_times.append(execution_time)
        
        print(f"Query: {query}")
        print(f"Execution Time: {execution_time:.2f}s")
        print(f"Status: {result['status']}")
        print()
    
    avg_time = sum(execution_times) / len(execution_times)
    print(f"Average Execution Time: {avg_time:.2f}s")
    print(f"Fastest: {min(execution_times):.2f}s")
    print(f"Slowest: {max(execution_times):.2f}s")


# =====================================================
# EXAMPLE 7: Multi-Turn Conversation (Entity History)
# =====================================================

async def example_multi_turn():
    """Demonstrate multi-turn conversation capability."""
    print("\n" + "=" * 80)
    print("EXAMPLE 7: Multi-Turn Conversation")
    print("=" * 80)
    
    # First query establishes geography context
    result1 = await run_hospital_agent(
        query="What is the revenue in the South region?",
        current_user="admin",
        session_id="multi_turn_session"
    )
    
    print("First Query - Establish Context:")
    print(f"Response:\n{result1['response']}")
    
    # Second query can reference earlier context
    # (In future, this could be enhanced with full message history)
    result2 = await run_hospital_agent(
        query="What about admissions for the same region?",
        current_user="admin",
        session_id="multi_turn_session"
    )
    
    print("\nSecond Query - Related to Context:")
    print(f"Response:\n{result2['response']}")


# =====================================================
# EXAMPLE 8: Async Concurrent Queries
# =====================================================

async def example_concurrent_queries():
    """Execute multiple queries concurrently."""
    print("\n" + "=" * 80)
    print("EXAMPLE 8: Concurrent Query Execution")
    print("=" * 80)
    
    queries = [
        ("admin", "What is the revenue in the South region?"),
        ("admin", "How many admissions in the North?"),
        ("admin", "What is the occupancy rate in the East?"),
        ("admin", "Show me discharge statistics for the West region?")
    ]
    
    # Run all queries concurrently
    import time
    start = time.time()
    
    tasks = [
        run_hospital_agent(
            query=query,
            current_user=user,
            session_id=f"session_{i}_{datetime.now().timestamp()}"
        )
        for i, (user, query) in enumerate(queries)
    ]
    
    results = await asyncio.gather(*tasks)
    
    elapsed = time.time() - start
    
    for i, (query, result) in enumerate(zip([q[1] for q in queries], results)):
        print(f"\n--- Query {i+1} ---")
        print(f"Query: {query}")
        print(f"Status: {result['status']}")
        print(f"KPI: {result['kpi']}")
        print(f"Geography: {result['geography']}")
        print(f"Rows: {result['rows_returned']}")
    
    print(f"\nTotal Concurrent Execution Time: {elapsed:.2f}s")


# =====================================================
# EXAMPLE 9: SQL Inspection
# =====================================================

async def example_sql_inspection():
    """Inspect generated SQL queries."""
    print("\n" + "=" * 80)
    print("EXAMPLE 9: SQL Inspection")
    print("=" * 80)
    
    result = await run_hospital_agent(
        query="What is the total revenue by hospital in the South region?",
        current_user="admin",
        session_id=f"session_{datetime.now().timestamp()}"
    )
    
    print(f"Query: What is the total revenue by hospital in the South region?")
    print(f"\nGenerated SQL:")
    print(f"---")
    print(result['sql_used'])
    print(f"---")
    
    print(f"\nExecution Metadata:")
    print(f"Rows Returned: {result['rows_returned']}")
    print(f"Execution Time: {result['execution_time']}")


# =====================================================
# EXAMPLE 10: Response Metadata Analysis
# =====================================================

async def example_metadata_analysis():
    """Analyze response metadata."""
    print("\n" + "=" * 80)
    print("EXAMPLE 10: Response Metadata Analysis")
    print("=" * 80)
    
    result = await run_hospital_agent(
        query="What is the revenue in the South region?",
        current_user="admin",
        session_id=f"session_{datetime.now().timestamp()}"
    )
    
    print(f"Session: {result['session_id']}")
    print(f"User: {result['user']}")
    print(f"Role: {result['role']}")
    print(f"KPI: {result['kpi']}")
    print(f"Geography: {result['geography']}")
    print(f"Status: {result['status']}")
    print(f"\nMetadata:")
    for key, value in result['metadata'].items():
        print(f"  {key}: {value}")
    
    print(f"\nExecution Timeline:")
    print(f"  Start: {result['execution_time']['start']}")
    print(f"  End: {result['execution_time']['end']}")


# =====================================================
# MAIN: Run All Examples
# =====================================================

async def main():
    """Run all examples."""
    
    examples = [
        ("Basic Query", example_basic_query),
        ("Multi-Filter Query", example_multi_filter_query),
        ("RBAC Query", example_rbac_query),
        ("Error Handling", example_error_handling),
        ("Different Roles", example_different_roles),
        ("Performance Metrics", example_performance),
        ("Multi-Turn Conversation", example_multi_turn),
        ("Concurrent Queries", example_concurrent_queries),
        ("SQL Inspection", example_sql_inspection),
        ("Metadata Analysis", example_metadata_analysis),
    ]
    
    print("\n" + "=" * 80)
    print("HOSPITAL AGENT - USAGE EXAMPLES")
    print("=" * 80)
    
    for name, example_func in examples:
        try:
            print(f"\n\nRunning: {name}")
            await example_func()
        except Exception as e:
            print(f"Error in {name}: {e}")


if __name__ == "__main__":
    # Run specific example
    # asyncio.run(example_basic_query())
    
    # Run all examples
    asyncio.run(main())
