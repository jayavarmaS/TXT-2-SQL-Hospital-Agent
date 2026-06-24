# Hospital Agent API - Testing Guide

## Quick Start Testing

### Step 1: Start the API Server

```bash
cd d:\CLIENT\13-6updated
python api_server.py
```

**Expected Output:**
```
INFO:     Started server process [XXXX]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8001
```

### Step 2: Open Swagger UI

Navigate to: http://localhost:8001/docs

### Step 3: Test Query Endpoint

1. Click on `POST /query`
2. Click "Try it out"
3. Enter test data:

```json
{
  "query": "What is the revenue for Apollo Coimbatore?",
  "username": "david",
  "session_id": null
}
```

4. Click "Execute"

**Expected Response (200 OK):**
```json
{
  "clarification_required": true,
  "prompt": "Which geography are you interested in for the revenue data?",
  "options": [
    "Apollo Ahmedabad",
    "Apollo Bangalore",
    "Apollo Chennai",
    "Apollo Coimbatore",
    ...
  ],
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "node": "filter_resolution_node"
}
```

5. **Copy the `session_id`** from response

### Step 4: Test Clarify Endpoint

1. Click on `POST /clarify`
2. Click "Try it out"
3. Enter test data:

```json
{
  "session_id": "<paste-session-id-here>",
  "answer": "4"
}
```

4. Click "Execute"

**Expected Response (200 OK):**
```json
{
  "clarification_required": false,
  "final_response": "The revenue for Apollo Coimbatore is ₹3,800,000. This KPI reflects the total earnings for the specified hospital.",
  "sql_query": "SELECT hm.revenue FROM hospital_metrics hm JOIN hospitals h ON hm.hospital = h.hospital_name WHERE h.hospital_name = 'Apollo Coimbatore'",
  "result_data": [
    {
      "revenue": 3800000
    }
  ],
  "conversation_history": [...],
  "entity_history": {...},
  "session_id": null
}
```

---

## Step 5: Test with Streamlit UI

### Start Streamlit

In a **new terminal**:

```bash
cd d:\CLIENT\13-6updated
streamlit run streamlit_api_client.py
```

**Expected Output:**
```
You can now view your Streamlit app in your browser.

Local URL: http://localhost:8501
Network URL: http://192.168.x.x:8501
```

### Test Flow

1. **Sign In**
   - Enter username: `david`
   - Click "Sign In"

2. **Ask Question**
   - Type: "What is the revenue for Apollo Coimbatore?"
   - Press Enter

3. **Select Option**
   - Buttons will appear with geography options
   - Click on "Apollo Coimbatore" button

4. **View Results**
   - Response should show: "The revenue for Apollo Coimbatore is ₹3,800,000..."
   - Click "View SQL" to see the generated query
   - Click "View Data" to see raw results

---

## Debugging the 500 Error

If you encounter a 500 error on the `/clarify` endpoint, follow these steps:

### 1. Check Terminal Logs

Look for the detailed debug output in the API server terminal:

```
================================================================================
CLARIFY ENDPOINT CALLED
================================================================================
Session ID: 550e8400-e29b-41d4-a716-446655440000
Answer: 4

Retrieved session - Node: filter_resolution_node
Original query: What is the revenue for Apollo Coimbatore?

--- Resuming agent execution ---
[Agent logs...]

--- Agent execution completed ---
Final response length: 150
SQL query: SELECT hm.revenue FROM ...
Result data type: <class 'list'>
Result data: [{'revenue': 3800000}]

--- Deleting session 550e8400-e29b-41d4-a716-446655440000 ---

--- Building response ---
Cleaned SQL: SELECT hm.revenue FROM ...

--- Response structure ---
clarification_required: <class 'bool'> = False
final_response: length=150
sql_query: <class 'str'> = SELECT hm.revenue FROM ...
result_data: <class 'list'> = [{'revenue': 3800000}]
conversation_history: <class 'list'> with 2 items
entity_history: <class 'dict'> with 5 items
session_id: <class 'NoneType'> = None

--- Creating QueryResponse object ---
✓ QueryResponse created successfully
```

### 2. If Exception Occurs

Look for:

```
!!! EXCEPTION OCCURRED !!!
Exception type: ValidationError
Exception message: ...
Traceback (most recent call last):
  ...
```

### 3. Common Issues

#### Issue: ValidationError on Pydantic Model

**Symptom:**
```
ValidationError: 1 validation error for QueryResponse
result_data
  value is not a valid list (type=type_error.list)
```

**Cause:** `result_data` is not a list or contains non-serializable objects

**Fix:** Check the `result_data` field in agent output

#### Issue: JSON Serialization Error

**Symptom:**
```
TypeError: Object of type Decimal is not JSON serializable
```

**Cause:** Database returns `Decimal` objects that aren't JSON-serializable

**Fix:** Convert to float in agent response formatter

#### Issue: Session Not Found

**Symptom:**
```
HTTPException: 404 - Session not found or expired
```

**Cause:** Session timeout (30 minutes) or invalid session_id

**Fix:** Get a fresh session_id from `/query` endpoint

---

## Test Cases

### Test Case 1: Basic Query with Clarification

**Input:**
```json
{
  "query": "What is the revenue for Apollo Coimbatore?",
  "username": "david"
}
```

**Expected Flow:**
1. `/query` returns clarification request with 21 geography options
2. User selects option 4 (Apollo Coimbatore)
3. `/clarify` returns final answer with revenue = 3,800,000

**Verification:**
- ✅ Geography resolved to `hospital=Apollo Coimbatore`
- ✅ SQL query includes `WHERE h.hospital_name = 'Apollo Coimbatore'`
- ✅ Result shows `revenue: 3800000`

---

### Test Case 2: Query with Missing KPI

**Input:**
```json
{
  "query": "Show me data for South region",
  "username": "david"
}
```

**Expected Flow:**
1. `/query` returns clarification request for KPI selection
2. User selects option (e.g., "revenue")
3. `/clarify` returns final answer with KPI data

**Verification:**
- ✅ KPI clarification prompt appears
- ✅ Options include: admissions, discharges, revenue, occupancy_rate
- ✅ Final query uses selected KPI column

---

### Test Case 3: RBAC Access Control

**Input (Zone Manager):**
```json
{
  "query": "What is the revenue for Apollo Mumbai?",
  "username": "jai"
}
```

**Expected Result:**
- ✅ If `jai` has access to West zone (where Mumbai is), query succeeds
- ❌ If `jai` doesn't have access, returns 403 Permission Denied

**Input (Admin):**
```json
{
  "query": "What is the revenue for Apollo Mumbai?",
  "username": "david"
}
```

**Expected Result:**
- ✅ Admin (david) can access all data

---

## Performance Testing

### Check Response Times

```bash
# Time the /query endpoint
time curl -X POST http://localhost:8001/query \
  -H "Content-Type: application/json" \
  -d '{"query": "revenue for Apollo Chennai", "username": "david"}'
```

**Expected:** < 5 seconds for first query (includes Milvus search)

### Check Session Cleanup

```bash
# Check active sessions
curl http://localhost:8001/status
```

**Expected Output:**
```json
{
  "status": "running",
  "active_sessions": 0,
  "timestamp": "2026-06-19T10:30:00.000Z"
}
```

---

## Troubleshooting

### Problem: API Server Won't Start

**Error:**
```
Address already in use
```

**Solution:**
```bash
# Kill process on port 8001
netstat -ano | findstr :8001
taskkill /PID <process-id> /F

# Or change port in api_server.py
port=8002
```

### Problem: Milvus Connection Error

**Error:**
```
MilvusException: <RpcError of RPC that terminated with:...>
```

**Solution:**
```bash
# Check if Milvus is running
docker ps | findstr milvus

# Restart Milvus
docker-compose up -d milvus
```

### Problem: Database Connection Error

**Error:**
```
OperationalError: could not connect to server
```

**Solution:**
```bash
# Check if PostgreSQL is running
docker ps | findstr postgres

# Restart PostgreSQL
docker-compose up -d postgres
```

---

## API Endpoint Reference

### GET /
Health check and API info

### POST /query
Submit new query or continue conversation

**Request:**
```json
{
  "query": "string",
  "username": "string",
  "session_id": "string | null"
}
```

**Response:** `QueryResponse` or `ClarificationResponse`

### POST /clarify
Submit clarification answer

**Request:**
```json
{
  "session_id": "string",
  "answer": "string"
}
```

**Response:** `QueryResponse` or `ClarificationResponse`

### GET /health
Server health status

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2026-06-19T10:30:00.000Z"
}
```

### GET /status
Server status with session count

**Response:**
```json
{
  "status": "running",
  "active_sessions": 0,
  "timestamp": "2026-06-19T10:30:00.000Z"
}
```

---

## Success Criteria

✅ **All tests pass when:**

1. API server starts without errors
2. `/query` endpoint returns clarification with options
3. `/clarify` endpoint returns final answer with:
   - Formatted response text
   - Valid SQL query
   - Result data as list of dicts
4. Streamlit UI displays results correctly
5. Geography resolution is accurate (Apollo Coimbatore → South)
6. RBAC rules are enforced
7. No 500 errors in normal flow
8. Session cleanup works properly

---

**Last Updated:** 2026-06-19  
**Version:** 1.0
