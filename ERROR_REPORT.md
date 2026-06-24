# Hospital Agent API Backend - Error Report

## Executive Summary

This document lists all errors encountered during the development and testing of the Hospital Agent API backend implementation, along with their resolutions and current status.

---

## 1. ❌ AttributeError: 'function' object has no attribute 'HTTP_500_INTERNAL_SERVER_ERROR'

### **Error Details:**
```python
AttributeError: 'function' object has no attribute 'HTTP_500_INTERNAL_SERVER_ERROR'
```

### **Root Cause:**
- FastAPI endpoint function named `/status` conflicted with imported `status` module
- Python resolved `status` to the function name instead of the imported `status` module
- Attempted to access `status.HTTP_500_INTERNAL_SERVER_ERROR` but `status` was the function

### **Resolution:**
- Renamed endpoint function from `status()` to `get_status()`
- Replaced all `status.HTTP_xxx` references with plain integer constants
- Added explicit constants at top of file:
  ```python
  HTTP_200 = 200
  HTTP_400 = 400
  HTTP_403 = 403
  HTTP_404 = 404
  HTTP_422 = 422
  HTTP_500 = 500
  ```

### **Status:** ✅ **RESOLVED**

---

## 2. ❌ ValueError: Unsafe SQL keyword detected: EXEC

### **Error Details:**
```python
ValueError: Unsafe SQL keyword detected: EXEC
```

### **Root Cause:**
- SQL validation regex used pattern `r'\bEXEC\b'` to block malicious SQL
- However, the word "execution" in normal text (e.g., "execution_plan") contained "EXEC"
- Original regex didn't use word boundaries correctly

### **Resolution:**
- Changed regex from simple substring search to word-boundary regex:
  ```python
  r'\b(EXEC|DROP|DELETE|TRUNCATE|ALTER|CREATE|GRANT|REVOKE)\b'
  ```
- Now only matches complete keywords, not substrings within words

### **Status:** ✅ **RESOLVED**

---

## 3. ❌ Wrong Geography Resolution (Apollo Coimbatore → East)

### **Error Details:**
- User selected "Apollo Coimbatore" from clarification options
- System incorrectly resolved it to zone="East" instead of zone="South"
- Database has correct mapping: `Apollo Coimbatore → South`

### **Root Cause:**
- Clarification options were displayed to user as numbered list (1-21)
- User selected option by index (e.g., "4" for Apollo Coimbatore)
- Code interpreted the number as a search term instead of using it as a 1-based index
- Code searched Milvus again with user's answer string, getting wrong results

### **Resolution:**
- Modified code to save `_clarification_options` list into state before raising exception
- In resume function, parse answer as 1-based integer index
- Use index to retrieve exact option from saved list:
  ```python
  saved_options = state.pop("_clarification_options", [])
  try:
      idx = int(answer.strip()) - 1
      geography = saved_options[idx]
  except (ValueError, IndexError):
      geography = answer.strip()
  
  state["geography"] = geography
  ```

### **Status:** ✅ **RESOLVED**

---

## 4. ❌ TypeError: NoneType has no len()

### **Error Details:**
```python
TypeError: object of type 'NoneType' has no attribute '__len__'
```
(In Streamlit client when displaying data)

### **Root Cause:**
- Streamlit client attempted to check `len(msg["result"])` or `len(msg["options"])`
- API returned `None` for these fields instead of empty list
- No None-checks before calling `len()` or `isinstance()`

### **Resolution:**
- Added defensive None checks in Streamlit client:
  ```python
  if msg.get("result") and isinstance(msg["result"], list) and len(msg["result"]) > 0:
      # display results
  ```
- Ensured API returns `[]` instead of `None` for list fields

### **Status:** ✅ **RESOLVED**

---

## 5. ❌ SQL Returned as JSON String Wrapper

### **Error Details:**
- LLM sometimes wrapped SQL in JSON object:
  ```json
  {
    "sql_query": "SELECT ...",
    "execution_plan": {...}
  }
  ```
- Frontend/Streamlit received JSON wrapper instead of plain SQL string

### **Root Cause:**
- LLM prompt sometimes caused model to return structured JSON response
- No unwrapping logic in API response handler

### **Resolution:**
- Created `_clean_sql()` helper function in `api_server.py`:
  ```python
  def _clean_sql(raw: Optional[str]) -> Optional[str]:
      if not raw:
          return raw
      
      import json
      import re
      
      raw = raw.strip()
      if raw.startswith("{"):
          try:
              parsed = json.loads(raw)
              if isinstance(parsed, dict):
                  for key in ("sql_query", "sql", "query"):
                      if key in parsed and isinstance(parsed[key], str):
                          return parsed[key].strip()
          except Exception:
              pass
          m = re.search(r'"sql(?:_query)?"\s*:\s*"([^"]+)"', raw, re.DOTALL | re.IGNORECASE)
          if m:
              return m.group(1).strip()
      raw = re.sub(r"```(?:sql)?", "", raw, flags=re.IGNORECASE).replace("```", "").strip()
      return raw
  ```
- Applied this function before returning SQL in responses

### **Status:** ✅ **RESOLVED**

---

## 6. ⚠️ Variable Scoping Issue in `_clean_sql()`

### **Error Details:**
```python
NameError: name 're' is not defined
# or
NameError: name 'json' is not defined
```

### **Root Cause:**
- First version had `_re` variable that was incorrectly scoped
- Missing imports inside function scope

### **Resolution:**
- Moved `import json` and `import re` to **top of function**:
  ```python
  def _clean_sql(raw: Optional[str]) -> Optional[str]:
      if not raw:
          return raw
      
      import json  # ← Fixed: moved to top
      import re    # ← Fixed: moved to top
      
      # ... rest of function
  ```

### **Status:** ✅ **RESOLVED**

---

## 7. 🔴 **CURRENT ISSUE**: 500 Internal Server Error on `/clarify` Endpoint

### **Error Details:**
From server logs:
```
INFO:     127.0.0.1:51165 - "POST /clarify HTTP/1.1" 500 Internal Server Error
```

### **What We Know:**
1. ✅ Agent pipeline completes successfully (all 9 nodes execute)
2. ✅ Formatted response is generated
3. ✅ SQL query executes correctly
4. ✅ Results are returned (revenue = 3,800,000)
5. ❌ **BUT** `/clarify` endpoint returns 500 error instead of 200 OK

### **Observed Behavior:**
```
Node 9 completes:
Formatted Response: The revenue for Apollo Coimbatore is ₹3,800,000...

Then immediately:
INFO:     127.0.0.1:51165 - "POST /clarify HTTP/1.1" 500 Internal Server Error
```

### **Likely Root Causes:**
1. **Response serialization issue** - Something in the response dict cannot be JSON-serialized
2. **State cleanup issue** - Session deletion failing or state contains non-serializable objects
3. **Missing field** - Response model validation failing due to missing required field
4. **Type mismatch** - Field type doesn't match Pydantic model schema

### **Investigation Needed:**
- [ ] Check exact exception traceback (currently not visible in logs)
- [ ] Verify all fields in response match `QueryResponse` Pydantic model
- [ ] Check if `result_data` field has correct type (List[Dict])
- [ ] Verify session deletion doesn't cause issues
- [ ] Add try-except with detailed logging around response creation

### **Debugging Steps:**
1. Add detailed exception logging in `/clarify` endpoint:
   ```python
   except Exception as e:
       import traceback
       traceback.print_exc()
       print(f"ERROR DETAILS: {type(e).__name__}: {e}")
       raise HTTPException(
           status_code=HTTP_500,
           detail=f"Agent execution error: {str(e)}",
       )
   ```

2. Log response structure before returning:
   ```python
   print("RESPONSE STRUCTURE:")
   print(f"  clarification_required: {False}")
   print(f"  final_response length: {len(output['final_response'])}")
   print(f"  sql_query: {output.get('sql_query')}")
   print(f"  result_data type: {type(output.get('result_data'))}")
   ```

3. Test with curl to see full error response:
   ```bash
   curl -X POST http://localhost:8001/clarify \
     -H "Content-Type: application/json" \
     -d '{"session_id": "<session-id>", "answer": "4"}'
   ```

### **Status:** 🔴 **UNRESOLVED** - Requires debugging

---

## 8. ⚠️ Streamlit Client Stuck/Frozen

### **Error Details:**
- Streamlit UI becomes unresponsive
- Spinner keeps spinning indefinitely
- No error message displayed

### **Root Cause:**
- This is a **symptom** of Error #7 (500 error on `/clarify`)
- When API returns 500, Streamlit's exception handler may not catch it properly
- UI waits indefinitely for a valid response

### **Resolution:**
- **Primary**: Fix Error #7 (500 on /clarify)
- **Secondary**: Improve error handling in Streamlit client:
  ```python
  try:
      response = clarify_api(session_id, answer)
      # ... process response
  except requests.exceptions.RequestException as e:
      st.error(f"Network error: {e}")
  except Exception as e:
      st.error(f"Error: {e}")
  finally:
      st.session_state.pending_clarification = None
  ```

### **Status:** ⚠️ **BLOCKED** - Waiting for Error #7 resolution

---

## 9. ⚠️ PyMilvus Deprecation Warnings

### **Error Details:**
```
PyMilvusDeprecationWarning: `connections.connect` is an ORM-style PyMilvus API 
and will be removed in PyMilvus 3.1. Use `MilvusClient` instead.
```

### **Root Cause:**
- Code uses old ORM-style PyMilvus API
- PyMilvus 3.x recommends new `MilvusClient` API

### **Impact:**
- ⚠️ **Low priority** - code still works
- Will break in future PyMilvus 3.1 release

### **Recommended Action:**
- Refactor `app/tools/milvus_search.py` to use new API:
  ```python
  from pymilvus import MilvusClient
  
  client = MilvusClient(uri="http://localhost:19530")
  results = client.search(
      collection_name="geo_enum",
      data=[embedding],
      limit=top_k
  )
  ```

### **Status:** ⚠️ **DEFERRED** - Technical debt, not blocking

---

## Summary Table

| # | Error | Status | Priority |
|---|-------|--------|----------|
| 1 | `AttributeError` on status function | ✅ Resolved | - |
| 2 | `ValueError` on "EXEC" keyword | ✅ Resolved | - |
| 3 | Wrong geography resolution | ✅ Resolved | - |
| 4 | `TypeError: NoneType has no len()` | ✅ Resolved | - |
| 5 | SQL wrapped in JSON | ✅ Resolved | - |
| 6 | Variable scoping in `_clean_sql()` | ✅ Resolved | - |
| 7 | **500 error on `/clarify`** | 🔴 **UNRESOLVED** | 🔴 **CRITICAL** |
| 8 | Streamlit frozen | ⚠️ Blocked by #7 | 🔴 **HIGH** |
| 9 | PyMilvus deprecation warnings | ⚠️ Deferred | 🟡 Low |

---

## Next Steps

### **Immediate Actions Required:**

1. **Add detailed exception logging** to `/clarify` endpoint in `api_server.py`
2. **Capture full traceback** when 500 error occurs
3. **Verify response structure** matches Pydantic schema
4. **Test with curl** to see raw error response
5. **Check uvicorn logs** for additional error details

### **Testing Checklist:**

- [ ] Start API server: `python api_server.py`
- [ ] Make `/query` request via Swagger
- [ ] Note the session_id from clarification response
- [ ] Make `/clarify` request with session_id and answer
- [ ] Check terminal for full exception traceback
- [ ] Verify response structure in code

---

## File References

- **API Server:** `d:\CLIENT\13-6updated\api_server.py`
- **Hospital Agent:** `d:\CLIENT\13-6updated\app\agents\hospital_agent.py`
- **Streamlit Client:** `d:\CLIENT\13-6updated\streamlit_api_client.py`
- **Error Logs:** User-provided terminal output
- **Database Check:** `d:\CLIENT\13-6updated\check_apollo.py`

---

**Last Updated:** 2026-06-19  
**Report By:** Kiro AI Assistant
