# ⚡ QUICK START — Run in 3 Steps

## Step 1: Activate Environment
```powershell
cd d:\CLIENT\13-6updated
.\.venv\Scripts\Activate.ps1
```

**If you get an error, run this first:**
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

---

## Step 2: Run the Test Script
```powershell
python test_hospital_agent_quick.py
```

---

## Step 3: Check Output
You should see output like:
```
════════════════════════════════════════════════════════════════════════════════
🏥 HOSPITAL ANALYTICS AGENT — QUICK TEST
════════════════════════════════════════════════════════════════════════════════

────────────────────────────────────────────────────────────────────────────────
TEST: Simple Revenue Query
Query: What is the total revenue for the South region in January?
User: admin
────────────────────────────────────────────────────────────────────────────────

════════════════════════════════════════════════════════════════════════════════
NODE 1: REPHRASE & NER
════════════════════════════════════════════════════════════════════════════════
✓ Rephrased  : What is the total revenue for the South region in January?
✓ KPI        : Revenue
✓ Geography  : South
✓ Hospital   : None
✓ Department : None
✓ Time Period: January

... [more output] ...

✅ SUCCESS!

[Final formatted response]
```

---

## 🔧 Other Methods to Run

### Interactive CLI (Manual Input)
```powershell
cd d:\CLIENT\13-6updated
.\.venv\Scripts\Activate.ps1
python app/agents/hospital_agent.py

# Then type your query when prompted:
# Enter Username: admin
# Hospital Query (type exit to quit): What is the revenue for South?
```

### Run with Specific User
```powershell
python -c "
import asyncio
from app.agents.hospital_agent import run_hospital_agent

asyncio.run(run_hospital_agent(
    query='Revenue for South in January?',
    current_user='admin'
))
"
```

### Run Full Test Suite
```powershell
# Creates comprehensive test
@"
import asyncio
from app.agents.hospital_agent import run_hospital_agent

async def tests():
    # Test 1
    r1 = await run_hospital_agent('Revenue for South?', current_user='admin')
    print('Test 1:', r1['success'])
    
    # Test 2
    r2 = await run_hospital_agent('Admissions for North?', current_user='admin')
    print('Test 2:', r2['success'])

asyncio.run(tests())
"@ | Out-File test.py

python test.py
```

---

## ✅ What to Expect

### If Everything Works ✅
```
✅ Agent starts
✓ Each node completes
✅ Query result returned
✅ Response formatted beautifully
```

### Common First-Run Issues

**Issue 1: "ModuleNotFoundError: No module named 'langgraph'"**
```powershell
# Solution: Install missing package
pip install langgraph langchain langchain-core
```

**Issue 2: "Milvus collection not found"**
```powershell
# Solution: Create collections
python scripts/create_collections.py
python scripts/ingest_metadata.py
```

**Issue 3: "PostgreSQL connection failed"**
```powershell
# Make sure PostgreSQL is running
# Check connection string in app/agents/hospital_agent.py
```

**Issue 4: "OpenRouter API key error"**
```powershell
# Set your API key
$env:OPENROUTER_API_KEY = "your-key-here"
```

---

## 📊 Run with Different Queries

After successful first test, try these:

```powershell
# Test different KPIs
python -c "
import asyncio
from app.agents.hospital_agent import run_hospital_agent

async def test_kpis():
    queries = [
        'Revenue for South?',
        'Admissions for North in January?',
        'Occupancy rate for East region?',
        'Discharges for West hospital?',
    ]
    for q in queries:
        r = await run_hospital_agent(q, current_user='admin')
        print(f'{q} -> {r[\"success\"]}')

asyncio.run(test_kpis())
"
```

---

## 🎯 Next: Integrate with Your App

Once tests pass, you can:

```python
# In your Flask/FastAPI app:
from app.agents.hospital_agent import run_hospital_agent
import asyncio

@app.post("/hospital-query")
async def hospital_query(query: str, user: str = "admin"):
    result = await run_hospital_agent(query, current_user=user)
    return {"response": result["response"], "success": result["success"]}
```

---

## 📞 Need Help?

1. Check [RUN_HOSPITAL_AGENT.md](./RUN_HOSPITAL_AGENT.md) for detailed guide
2. Check [HOSPITAL_AGENT_UPGRADE_GUIDE.md](./HOSPITAL_AGENT_UPGRADE_GUIDE.md) for architecture
3. Review console logs for error details

---

**Ready? Run this now:**
```powershell
cd d:\CLIENT\13-6updated && .\.venv\Scripts\Activate.ps1 && python test_hospital_agent_quick.py
```

🚀 **Let's go!**
