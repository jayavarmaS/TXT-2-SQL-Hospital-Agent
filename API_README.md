# Hospital Agent API Backend

## Overview

The Hospital Agent now exposes its 9-node agentic workflow through a FastAPI backend, enabling Swagger-based interaction and Streamlit integration with interactive clarification support.

## Architecture

```
┌─────────────────┐      HTTP/REST      ┌──────────────────┐
│   Streamlit     │ ◄─────────────────► │   FastAPI        │
│   Frontend      │                     │   Backend        │
└─────────────────┘                     └──────────────────┘
                                               │
                                               ▼
                                        ┌──────────────────┐
                                        │ Hospital Agent   │
                                        │ (9-node workflow)│
                                        └──────────────────┘
                                               │
                                               ▼
                                    ┌──────────┴──────────┐
                                    │                     │
                              ┌─────▼─────┐      ┌──────▼──────┐
                              │  Milvus   │      │ PostgreSQL  │
                              │  (Vector) │      │ (Relational)│
                              └───────────┘      └─────────────┘
```

## Key Changes

### Hospital Agent Modifications

1. **Added `ClarificationRequiredException`**: Replaces all `input()` calls
2. **State Serialization**: State can be saved and resumed across API calls
3. **Resume Capability**: Agent can continue from clarification point after user response

### API Endpoints

#### `POST /query`
Submit a new query or continue a conversation.

**Request:**
```json
{
  "query": "show revenue",
  "username": "jai",
  "session_id": "optional-uuid-for-continuing-conversation"
}
```

**Response (Complete):**
```json
{
  "clarification_required": false,
  "final_response": "The total revenue for Apollo Chennai in January is ₹2.5M...",
  "sql_query": "SELECT SUM(revenue) FROM hospital_metrics WHERE ...",
  "result_data": [{"revenue": 2500000}],
  "conversation_history": [...],
  "entity_history": {"kpi": "revenue", "geography": "Apollo Chennai"},
  "session_id": "uuid-for-follow-up"
}
```

**Response (Clarification Needed):**
```json
{
  "clarification_required": true,
  "prompt": "Select Geography:",
  "options": ["Apollo Chennai", "Apollo Mumbai", "Apollo Delhi", ...],
  "session_id": "uuid-to-resume",
  "node": "filter_resolution_node"
}
```

#### `POST /clarify`
Submit clarification answer to resume agent execution.

**Request:**
```json
{
  "session_id": "uuid-from-clarification-response",
  "answer": "1"
}
```

**Response:** Same as `/query` - either complete or another clarification

#### `GET /health`
Health check endpoint.

#### `GET /status`
Status with active session count.

## Running the System

### 1. Start the API Server

```bash
# Terminal 1
cd d:\CLIENT\13-6updated
.venv\Scripts\activate
python api_server.py
```

API will be available at `http://localhost:8000`
Swagger UI at `http://localhost:8000/docs`

### 2. Start Streamlit Frontend

```bash
# Terminal 2
cd d:\CLIENT\13-6updated
.venv\Scripts\activate
streamlit run streamlit_api_client.py
```

Frontend available at `http://localhost:8501`

### 3. Test with Swagger

1. Open `http://localhost:8000/docs`
2. Expand `POST /query`
3. Click "Try it out"
4. Enter request body:
```json
{
  "query": "show revenue",
  "username": "jai"
}
```
5. Click "Execute"
6. If clarification is needed, copy the `session_id` from response
7. Use `POST /clarify` with the session_id and your answer (e.g., "1")

## Example Flow

### Query Without Clarification

**Request:**
```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "total revenue in Apollo Chennai for Jan",
    "username": "jai"
  }'
```

**Response:**
```json
{
  "clarification_required": false,
  "final_response": "The total revenue for Apollo Chennai in January is ₹2,500,000.",
  ...
}
```

### Query With Clarification

**Step 1 - Initial Query:**
```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "show revenue",
    "username": "jai"
  }'
```

**Response:**
```json
{
  "clarification_required": true,
  "prompt": "Select Geography:",
  "options": ["Apollo Chennai", "Apollo Mumbai", ...],
  "session_id": "abc-123-def-456",
  "node": "filter_resolution_node"
}
```

**Step 2 - Submit Clarification:**
```bash
curl -X POST http://localhost:8000/clarify \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "abc-123-def-456",
    "answer": "1"
  }'
```

**Response:**
```json
{
  "clarification_required": false,
  "final_response": "The total revenue for Apollo Chennai is ₹5,200,000.",
  ...
}
```

## RBAC Enforcement

The API preserves complete RBAC enforcement:

```bash
# jai (Hospital_Manager for Apollo Chennai) tries to access Apollo Mumbai
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "revenue at Apollo Mumbai for Jan",
    "username": "jai"
  }'
```

**Response (403 Forbidden):**
```json
{
  "detail": "Access Denied.\n\nYou do not have permission to access data for 'Apollo Mumbai'.\n\nYour access is restricted to:\nHospital: Apollo Chennai\nRegion: South"
}
```

## Session Management

- Sessions expire after **30 minutes** of inactivity
- Each clarification creates a new session
- Sessions are stored in-memory (production should use Redis)
- Expired sessions are cleaned up automatically

## Testing the CLI (Still Works!)

The agent can still run in terminal mode:

```bash
python app/agents/hospital_agent.py
```

Clarifications now show as prompts with numbered options, just like before.

## Production Deployment

For production, update `api_server.py`:

1. Replace in-memory `SESSION_STORE` with Redis
2. Add authentication middleware
3. Configure CORS for specific origins
4. Enable HTTPS
5. Add request rate limiting
6. Configure logging to external service

## Troubleshooting

### API Server Won't Start
- Check if port 8000 is already in use
- Verify PostgreSQL is running on port 5433
- Verify Milvus is running on port 19530

### Clarification Not Working
- Check session hasn't expired (30 min timeout)
- Verify `session_id` matches the one from clarification response
- Check API server logs for errors

### RBAC Errors
- Verify username exists in `data/users.csv`
- Check user's role, zone, and hospital assignments
- Review RBAC filters in API response

## Files Modified

1. **`app/agents/hospital_agent.py`**
   - Added `ClarificationRequiredException`
   - Replaced `input()` calls with exception raises
   - Added `resume_from_clarification()` function
   - Added resume capability to `run_hospital_agent()`

2. **`api_server.py`** (new)
   - FastAPI application
   - Session management
   - Request/response models
   - Error handling

3. **`streamlit_api_client.py`** (new)
   - Streamlit UI
   - API client functions
   - Clarification handling

## Next Steps

- [ ] Capture SQL and results in API response
- [ ] Add Redis for production session storage
- [ ] Add authentication (JWT tokens)
- [ ] Add request logging
- [ ] Add metrics (Prometheus)
- [ ] Deploy to cloud (AWS/Azure/GCP)
