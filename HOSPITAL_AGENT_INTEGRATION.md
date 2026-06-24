# Hospital Agent Refactored - Integration Guide

## Overview

The Hospital Agent has been completely refactored to align with the Sales Agent architecture pattern, featuring:

- **Supervisor Agent** - Central orchestration and decision management
- **LLM-Driven Decisions** - No hardcoded business logic
- **Multi-turn Conversations** - Entity history and clarification support  
- **Dynamic Metadata** - Real-time retrieval from Milvus and database
- **Async/Await** - Scalable, non-blocking operations
- **Code-Based RBAC** - Security-enforced access control
- **Comprehensive Error Handling** - Retry logic and proper error reporting

## Architecture

```
User Query
    ↓
NODE 1: NER (LLM Entity Extraction)
    ↓
NODE 2: Filter Resolution (Milvus Enum Search)
    ├─ High confidence → Continue
    ├─ Ambiguous → Supervisor clarification
    └─ Resume
    ↓
NODE 3: Granularity Resolution (KPI → Column)
    ├─ High confidence → Continue
    ├─ Ambiguous → Supervisor clarification  
    └─ Resume
    ↓
NODE 4: Supervisor Clarification (LLM-managed)
    ├─ Generate user prompts
    ├─ Wait for user response
    └─ Resume appropriate node
    ↓
NODE 5: Table Selection (Dynamic schema retrieval)
    ↓
NODE 6: RBAC Validation (Code-based access control)
    ├─ Check role and permissions
    ├─ Apply filters
    └─ Validate access
    ↓
NODE 7: SQL Generation (LLM with schema context)
    ├─ LLM generates SQL based on schema
    ├─ Applies RBAC filters
    └─ SQL injection prevention
    ↓
NODE 8: SQL Validation (Safety checks)
    ├─ Check for dangerous keywords
    └─ Validate structure
    ↓
NODE 9: Query Execution (With retry logic)
    ├─ Execute SQL
    ├─ Retry on failure (max 3 attempts)
    └─ Return results
    ↓
NODE 10: Response Formatting (LLM-formatted response)
    ├─ Create professional summary
    ├─ Include context and insights
    └─ Return final response
    ↓
Final Response
```

## Usage

### Basic Async Usage

```python
import asyncio
from app.agents.hospital_agent import run_hospital_agent

async def main():
    result = await run_hospital_agent(
        query="What is the revenue in the South region for January?",
        current_user="admin",
        session_id="session_001"
    )
    
    print(f"Status: {result['status']}")
    print(f"Response:\n{result['response']}")
    print(f"SQL Used:\n{result['sql_used']}")

asyncio.run(main())
```

### Response Structure

```python
{
    "status": "success" | "error",
    "response": "User-friendly formatted response",
    "session_id": "session_001",
    "user": "admin",
    "role": "Admin",
    "kpi": "Revenue",
    "geography": "South",
    "sql_used": "SELECT ...",
    "rows_returned": 42,
    "metadata": {
        "rows_returned": 42,
        "timestamp": "2026-06-15T10:30:00",
        "user": "admin",
        "role": "Admin"
    },
    "execution_time": {
        "start": "2026-06-15T10:30:00",
        "end": "2026-06-15T10:30:05"
    }
}
```

### Flask Integration

```python
from flask import Flask, jsonify, request
import asyncio
from app.agents.hospital_agent import run_hospital_agent

app = Flask(__name__)

@app.route('/api/hospital-query', methods=['POST'])
def query_hospital():
    data = request.json
    query = data.get('query')
    user = data.get('user')
    session_id = data.get('session_id')
    
    # Run async agent
    result = asyncio.run(run_hospital_agent(
        query=query,
        current_user=user,
        session_id=session_id
    ))
    
    return jsonify(result)

if __name__ == "__main__":
    app.run(debug=True)
```

### FastAPI Integration

```python
from fastapi import FastAPI
from pydantic import BaseModel
import asyncio
from app.agents.hospital_agent import run_hospital_agent

app = FastAPI()

class QueryRequest(BaseModel):
    query: str
    user: str
    session_id: str

@app.post("/api/hospital-query")
async def query_hospital(request: QueryRequest):
    result = await run_hospital_agent(
        query=request.query,
        current_user=request.user,
        session_id=request.session_id
    )
    return result
```

## Configuration

Edit constants in `hospital_agent.py`:

```python
ENUM_AUTO_THRESHOLD = 0.85              # Auto-select if score ≥ this
COLUMN_AUTO_THRESHOLD = 0.80            # Auto-select KPI if score ≥ this
CLARIFICATION_LOWER_BOUND = 0.75        # Ask user if score ≥ this
CLARIFICATION_UPPER_BOUND = 0.95        # Upper bound for ambiguity
MAX_RETRIES = 3                         # Retry failed queries
```

## Key Enhancements

### 1. Supervisor Agent (Node 4)
- Centralized clarification management
- LLM-driven user interaction
- Manages resume workflows after clarification
- Tracks pending clarifications

### 2. LLM-Driven SQL Generation (Node 7)
- **Before**: Hardcoded template with if/else logic
- **After**: LLM generates SQL based on:
  - Schema context (tables, columns, types)
  - User filters and intent
  - RBAC restrictions
  - Query semantics

### 3. Dynamic Metadata Retrieval (Nodes 2, 3, 5, 7)
- **Enum Values**: Search Milvus `hospital_enum_metadata` collection
- **Column Mapping**: Search Milvus `hospital_column_metadata` for KPI→Column
- **Schema**: Retrieve live schema from database information_schema
- **No Hardcoded Lists**: All data driven from collections and database

### 4. Multi-turn Conversations
- `entity_history` tracks all mentioned entities
- Resume workflows continue from clarification point
- Session context maintained across turns
- Message history for potential future expansion

### 5. Async/Await
- All I/O operations non-blocking
- Database queries async
- Milvus searches async
- LLM calls non-blocking
- Scalable for many concurrent users

### 6. RBAC (Code-Based)
- Remains fully code-based for security
- Enforces role-based restrictions:
  - **Admin**: No restrictions
  - **Regional_Manager**: Zone restricted
  - **Hospital_Manager/Doctor/Analyst**: Hospital + Zone restricted
- Access validation prevents unauthorized data access

## State Management

`HospitalState` TypedDict includes:

### Session Management
```python
session_id: str              # Unique session identifier
user_id: str                 # User identifier
current_user: Optional[str]  # Current logged-in user
user_role: Optional[str]     # User's role (Admin, Regional_Manager, etc.)
```

### Entity Extraction
```python
extracted_kpi: Optional[str]           # Extracted KPI
extracted_geography: Optional[str]     # Extracted geography
extracted_hospital: Optional[str]      # Extracted hospital
entity_history: Dict[str, List[str]]   # Historical entities
```

### Clarification Workflow
```python
needs_clarification: bool               # Flag if clarification needed
clarification_type: Optional[str]       # Type: 'geography', 'kpi', etc.
clarification_message: Optional[str]    # Message for user
pending_clarifications: List[Dict]      # List of pending clarifications
```

### Resolution
```python
resolved_geography: Optional[str]       # Resolved geography
resolved_kpi: Optional[str]             # Resolved KPI
resolved_column: Optional[str]          # Resolved column name
resolved_table: Optional[str]           # Resolved table name
resolved_filters: Dict[str, Any]        # All resolved filters
```

### Execution Metrics
```python
execution_error: Optional[str]          # Any errors encountered
retry_count: int                        # Current retry count
execution_start_time: Optional[str]     # Start timestamp
execution_end_time: Optional[str]       # End timestamp
```

## Error Handling

All nodes implement comprehensive error handling:

```python
try:
    # Node operation
    logger.info("Operation details")
except SomeError as e:
    logger.error(f"Error: {e}")
    state["execution_error"] = f"Error message: {str(e)}"
except Exception as e:
    logger.error(f"Unexpected error: {e}")
    state["execution_error"] = f"Unexpected error: {str(e)}"
```

## Logging

All operations logged with structured logging:

```
2026-06-15 10:30:00 - hospital_agent - INFO - NODE 1: NER + Entity Extraction
2026-06-15 10:30:01 - hospital_agent - INFO - Extracted Entities: {...}
2026-06-15 10:30:02 - hospital_agent - INFO - NODE 2: Filter Resolution
2026-06-15 10:30:03 - hospital_agent - INFO - Auto-selected geography: South
```

## Testing

### Test with CLI

```bash
cd d:\CLIENT\13-6updated
python -m app.agents.hospital_agent
```

### Test Specific Scenarios

```python
# Test NER
query = "What is the revenue in the South region for January?"
state = await ner_node(state)

# Test Filter Resolution  
state = await filter_resolution_node(state)

# Test Clarification
state = await supervisor_clarification_node(state)
```

## Migration from Old Agent

### Old Synchronous Call
```python
CURRENT_USER = "admin"
result = run_hospital_agent("What is revenue in South?")
print(result)
```

### New Async Call
```python
import asyncio

async def main():
    result = await run_hospital_agent(
        query="What is revenue in South?",
        current_user="admin",
        session_id="session_001"
    )
    print(result["response"])

asyncio.run(main())
```

## Requirements

- `pymilvus`: Milvus vector database
- `sqlalchemy`: Database ORM
- `pandas`: Data processing
- `openai`: LLM API (OpenRouter)
- `asyncio`: Async support (built-in)

All requirements already in `requirements.txt`.

## Dependencies Already Present

- `openrouter_client`: LLM client configured
- `get_embedding`: Embedding function for Milvus
- `DATABASE_URL`: Database connection string

## Troubleshooting

### Milvus Connection Error
```
Error: Connection failed
Solution: Verify Milvus running on localhost:19530
```

### Collections Not Found
```
Error: hospital_enum_metadata collection not found
Solution: Run: python scripts/create_collections.py
```

### RBAC Access Denied
```
Error: ACCESS DENIED: User can access only South data
Solution: Verify user role and permissions in users table
```

### LLM API Error
```
Error: API key not found
Solution: Set OPENROUTER_API_KEY environment variable
```

## Performance Optimization

1. **Connection Pooling**: SQLAlchemy handles database connection pooling
2. **Milvus Caching**: Collections cached in memory during execution
3. **Async Parallelization**: Multiple I/O operations run concurrently
4. **Retry Logic**: Automatic retry with exponential backoff strategy

## Future Enhancements

1. **Message History**: Expand to multi-turn with full conversation context
2. **LangGraph Integration**: Use LangGraph for state machine management
3. **Tool Calling**: Enable agent to call custom tools
4. **Follow-up Questions**: Track entity context for follow-ups
5. **Streaming Responses**: Stream LLM responses for better UX

## Support

For issues or questions, refer to:
- Logging output for detailed execution trace
- State dumps for debugging
- Error messages for specific failures
