# 🚀 Running the Hospital Agent — Complete Guide

## 📋 Prerequisites Checklist

Before running, ensure you have:

- ✅ Python 3.10+ environment (.venv activated)
- ✅ PostgreSQL running with `hospital_db` database
- ✅ Milvus running (vector database)
- ✅ OpenRouter API key configured
- ✅ All dependencies installed

### Quick Prerequisites Check

```powershell
# 1. Activate environment
cd d:\CLIENT\13-6updated
.\.venv\Scripts\Activate.ps1

# 2. Check Python version
python --version

# 3. Check PostgreSQL running
# Verify connection manually or check logs

# 4. Check Milvus running
# Should be accessible at localhost:19530

# 5. Verify dependencies
pip list | grep -E "(langgraph|sqlalchemy|pandas|milvus)"
```

---

## 🔧 Setup Steps

### Step 1: Activate Virtual Environment

```powershell
cd d:\CLIENT\13-6updated

# Windows
.\.venv\Scripts\Activate.ps1

# If you get execution policy error:
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

### Step 2: Verify All Collections Exist

```powershell
# Run collection check
python scripts/check_collections.py

# Expected output:
# ✅ hospital_enum_metadata exists
# ✅ hospital_column_metadata exists
```

**If collections missing:**
```powershell
# Create collections
python scripts/create_collections.py

# Ingest metadata
python scripts/ingest_metadata.py

# Verify again
python scripts/check_collections.py
```

### Step 3: Set Environment Variables

```powershell
# Create .env file in root (if not exists)
# Or set environment variables:

$env:OPENROUTER_API_KEY = "your-key-here"
$env:POSTGRES_URL = "postgresql://hospital_user:hospital_pass@localhost:5433/hospital_db"
```

---

## 🏃 Running the Agent

### Method 1: Interactive CLI (Easiest)

```powershell
# Run the interactive script
python app/agents/hospital_agent.py

# Follow prompts:
# Enter Username: admin
# Hospital Query (type exit to quit): What is the revenue for South region in January?
```

### Method 2: Python Script

Create `test_hospital_agent.py`:

```python
import asyncio
from app.agents.hospital_agent import run_hospital_agent

async def main():
    # Test 1: Simple query
    print("\n" + "="*80)
    print("TEST 1: Simple Query (Auto-Resolve)")
    print("="*80)
    
    result = await run_hospital_agent(
        query="What is the revenue for South region in January?",
        current_user="admin",
        session_id="test_001"
    )
    
    print(f"Success: {result['success']}")
    print(f"Response: {result['response']}")
    
    # Test 2: Ambiguous query (triggers clarification)
    print("\n" + "="*80)
    print("TEST 2: Ambiguous Query (Supervisor Clarification)")
    print("="*80)
    
    result = await run_hospital_agent(
        query="What is the revenue for the region in January?",
        current_user="admin",
        session_id="test_002"
    )
    
    print(f"Success: {result['success']}")
    print(f"Response: {result['response']}")
    
    # Test 3: Different user role
    print("\n" + "="*80)
    print("TEST 3: RBAC Test (Regional Manager)")
    print("="*80)
    
    result = await run_hospital_agent(
        query="What is the revenue for the North region in January?",
        current_user="regional_manager",  # Assuming this user exists
        session_id="test_003"
    )
    
    print(f"Success: {result['success']}")
    print(f"Response: {result['response']}")

if __name__ == "__main__":
    asyncio.run(main())
```

Run it:
```powershell
python test_hospital_agent.py
```

### Method 3: FastAPI Server (For Production)

Create `hospital_api.py`:

```python
from fastapi import FastAPI
from pydantic import BaseModel
import asyncio
from app.agents.hospital_agent import run_hospital_agent

app = FastAPI(title="Hospital Analytics API")

class QueryRequest(BaseModel):
    query: str
    user: str = "admin"
    session_id: str = "api_session"

@app.post("/analyze")
async def analyze_hospital_query(request: QueryRequest):
    """Run hospital analytics query"""
    result = await run_hospital_agent(
        query=request.query,
        current_user=request.user,
        session_id=request.session_id
    )
    return {
        "success": result["success"],
        "response": result["response"],
        "state": result["state"]
    }

@app.get("/health")
async def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

Run it:
```powershell
pip install fastapi uvicorn
python hospital_api.py

# Test with curl:
# curl -X POST "http://localhost:8000/analyze" -H "Content-Type: application/json" -d "{\"query\": \"Revenue for South?\"}"
```

---

## 📊 Test Scenarios

### Scenario 1: Auto-Resolve (No Clarification)
```
Query: "What is the revenue for the South region in January?"

Expected Flow:
✓ NER: Extract KPI=Revenue, Geography=South, Time=January
✓ Filter Resolution: Auto-resolve geography (high confidence)
✓ Granularity Resolution: Auto-resolve KPI (high confidence)
✓ Table Selection: Select hospital_metrics
✓ RBAC: Admin has full access
✓ SQL Generation: Generate query
✓ Execute: Return result

Result: Immediate response with data
```

### Scenario 2: Ambiguous Geography (Triggers Clarification)
```
Query: "What is the revenue for the region in January?"

Expected Flow:
✓ NER: Extract KPI=Revenue, Geography="region" (vague), Time=January
✓ Filter Resolution: 
  ⚠ Multiple matches found for "region"
  → Sets needs_clarification=True
  → Pending: "Which region? [North, South, East, West]"
✓ Supervisor: LLM picks best option
✓ Resume: Filter resolution completes
✓ Continue: Rest of pipeline

Result: Response after clarification
```

### Scenario 3: RBAC Denial (Access Denied)
```
User: Regional_Manager (zone=South)
Query: "What is the revenue for the North region?"

Expected Flow:
✓ NER: Extract entities
✓ Filter Resolution: Auto-resolve North
✓ RBAC: 
  ✗ User can only access South data
  ✗ Requested: North
  → ERROR: "ACCESS DENIED"

Result: Access denied message
```

### Scenario 4: Different KPI
```
Query: "What are the total admissions for the South region in January?"

Expected Flow:
✓ NER: Extract KPI=Admissions (instead of Revenue)
✓ Filter Resolution: Resolve geography
✓ Granularity Resolution: Resolve KPI → admissions column
✓ Rest of pipeline...

Result: Admissions data instead of revenue
```

---

## 🏃‍♂️ Quick Start Commands

### 1️⃣ Test CLI (Fastest)
```powershell
cd d:\CLIENT\13-6updated
.\.venv\Scripts\Activate.ps1
python app/agents/hospital_agent.py
```

### 2️⃣ Test Script (Comprehensive)
```powershell
# Create and run test
@"
import asyncio
from app.agents.hospital_agent import run_hospital_agent

asyncio.run(run_hospital_agent(
    query="Revenue for South in January?",
    current_user="admin"
))
"@ | Out-File test_run.py

python test_run.py
```

### 3️⃣ View Logs
```powershell
# Logs written to console and file (if configured)
# Check app/config/logging_config.py for log location
```

---

## 🐛 Common Issues & Solutions

### Issue 1: "Module not found: langgraph"
```powershell
# Solution: Install dependencies
pip install langgraph langchain langchain-core
```

### Issue 2: "Milvus collection not found"
```powershell
# Solution: Create and ingest collections
python scripts/create_collections.py
python scripts/ingest_metadata.py
```

### Issue 3: "PostgreSQL connection failed"
```powershell
# Solution: Verify connection string
# Check app/agents/hospital_agent.py line ~60:
# DATABASE_URL = "postgresql+psycopg2://hospital_user:hospital_pass@localhost:5433/hospital_db"

# Test connection:
python -c "from sqlalchemy import create_engine; engine = create_engine('postgresql://hospital_user:hospital_pass@localhost:5433/hospital_db'); print(engine.connect())"
```

### Issue 3: "OpenRouter API key not configured"
```powershell
# Solution: Set API key
$env:OPENROUTER_API_KEY = "sk-..."

# Or in code: app/config/openrouter_client.py
```

### Issue 4: "asyncio.run() error"
```powershell
# This is normal if running interactive CLI
# Solution: Use asyncio.run() wrapper for scripts
import asyncio
asyncio.run(run_hospital_agent(...))
```

---

## 🎯 Complete End-to-End Test

Copy and run this complete test:

```python
# save as test_complete.py
import asyncio
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))

from app.agents.hospital_agent import run_hospital_agent

async def run_tests():
    print("\n" + "="*80)
    print("HOSPITAL AGENT — COMPLETE TEST SUITE")
    print("="*80)
    
    tests = [
        {
            "name": "Test 1: Simple Revenue Query",
            "query": "What is the total revenue for the South region in January?",
            "user": "admin",
        },
        {
            "name": "Test 2: KPI Not Specified (Clarification)",
            "query": "I want to see metrics for the South region",
            "user": "admin",
        },
        {
            "name": "Test 3: Department Query",
            "query": "Revenue by department in the South region",
            "user": "admin",
        },
        {
            "name": "Test 4: All KPIs",
            "query": "Show all hospital metrics for South",
            "user": "admin",
        },
    ]
    
    for i, test in enumerate(tests, 1):
        print(f"\n{'─'*80}")
        print(f"Running: {test['name']}")
        print(f"Query: {test['query']}")
        print(f"User: {test['user']}")
        print(f"{'─'*80}")
        
        try:
            result = await run_hospital_agent(
                query=test["query"],
                current_user=test["user"],
                session_id=f"test_{i}"
            )
            
            print(f"\n✅ Success: {result['success']}")
            print(f"Response:\n{result['response']}\n")
            
        except Exception as e:
            print(f"\n❌ Error: {str(e)}\n")
            import traceback
            traceback.print_exc()
    
    print("\n" + "="*80)
    print("TEST SUITE COMPLETE")
    print("="*80)

if __name__ == "__main__":
    asyncio.run(run_tests())
```

Run it:
```powershell
cd d:\CLIENT\13-6updated
.\.venv\Scripts\Activate.ps1
python test_complete.py
```

---

## 📈 Expected Output

### Success Output:
```
================================================================================
NODE 1: REPHRASE & NER
================================================================================
✓ Rephrased  : What is the total revenue for the South region in January?
✓ KPI        : Revenue
✓ Geography  : South
✓ Hospital   : None
✓ Department : None
✓ Time Period: January

================================================================================
NODE 2: FILTER RESOLUTION
================================================================================
Searching geography: South
  Best match score: 0.9234
  ✓ Auto-resolved to: South

Searching hospital: None
✓ Resolved filters: {'zone': 'South', 'month': 'Jan'}

================================================================================
NODE 3: GRANULARITY RESOLUTION
================================================================================
Searching KPI: Revenue
  Best match score: 0.8756
  ✓ Auto-resolved: Revenue → hospital_metrics.revenue_total

✓ Granularity: {'table': 'hospital_metrics', 'column': 'revenue_total', 'concept': 'Revenue'}

... [continuing through all nodes] ...

NODE 9: RESPONSE FORMATTER
================================================================================

╔══════════════════════════════════════════════════════════════╗
║           HOSPITAL ANALYTICS SUMMARY                         ║
╚══════════════════════════════════════════════════════════════╝

User        : admin
Role        : Admin

KPI         : Revenue
Region      : South
Month       : January

Result      : 1,250,000 (if numeric)

Timestamp   : 2026-06-15T10:30:45.123456

╔══════════════════════════════════════════════════════════════╝
```

---

## ✅ Verification Checklist

After running, verify:

- ✅ Agent starts without errors
- ✅ Responses are returned (even if access denied)
- ✅ Logging shows all 9+ nodes executing
- ✅ Database queries execute successfully
- ✅ Different users get different results (RBAC)
- ✅ Clarifications work (LLM resolves ambiguity)
- ✅ Retry logic activates on errors
- ✅ No unhandled exceptions

---

## 📞 Quick Reference

| Task | Command |
|------|---------|
| Activate venv | `.\.venv\Scripts\Activate.ps1` |
| Run interactive | `python app/agents/hospital_agent.py` |
| Run tests | `python test_complete.py` |
| Check logs | Check console output or `app/config/logging_config.py` |
| Setup collections | `python scripts/create_collections.py` |
| Ingest metadata | `python scripts/ingest_metadata.py` |
| Start API | `python hospital_api.py` |

---

## 🎓 Next Steps

1. **Run interactive CLI** → test_hospital_agent.py
2. **Review logs** → Understand flow
3. **Run test suite** → test_complete.py
4. **Deploy as API** → hospital_api.py (FastAPI)
5. **Integrate with UI** → Call `/analyze` endpoint

**Happy Testing! 🚀**
