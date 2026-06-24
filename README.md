# 🏥 Hospital Analytics AI

A natural-language analytics system for hospital data. Users ask plain-English questions about KPIs — revenue, admissions, discharges, occupancy rate — and receive SQL-backed answers with full role-based access control (RBAC) and multi-turn conversation memory.

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Project Structure](#project-structure)
3. [Technology Stack](#technology-stack)
4. [Data Model](#data-model)
5. [Agent Pipeline (9 Nodes)](#agent-pipeline-9-nodes)
6. [Workflow: Query to Response](#workflow-query-to-response)
7. [Clarification Flow](#clarification-flow)
8. [RBAC System](#rbac-system)
9. [Vector Search (Milvus)](#vector-search-milvus)
10. [KPI Catalog](#kpi-catalog)
11. [Multi-Turn Conversation Memory](#multi-turn-conversation-memory)
12. [API Reference](#api-reference)
13. [Setup & Installation](#setup--installation)
14. [Data Ingestion Pipeline](#data-ingestion-pipeline)
15. [Running the System](#running-the-system)
16. [Environment Variables](#environment-variables)
17. [Known Users & Roles](#known-users--roles)
18. [Sample Queries](#sample-queries)

---

## Architecture Overview

The system is composed of four layers that communicate in a linear flow:

```
┌─────────────────────────────────────┐
│        Streamlit Chat UI            │  streamlit_api_client.py
│  Login → Chat → Clarification UI   │  (port served by streamlit)
└──────────────┬──────────────────────┘
               │  HTTP (REST)
               ▼
┌─────────────────────────────────────┐
│         FastAPI REST API            │  api_server.py
│  /query  /clarify  /health  /status │  port 8001
│  In-memory session store (30 min)   │
└──────────────┬──────────────────────┘
               │  Python function calls
               ▼
┌─────────────────────────────────────┐
│      Hospital Agent Pipeline        │  app/agents/hospital_agent.py
│  9-node sequential workflow         │
│  SupervisorAgent (LLM orchestrator) │
└──────┬────────────────┬─────────────┘
       │                │
       ▼                ▼
┌─────────────┐  ┌──────────────────────┐
│ PostgreSQL  │  │  Milvus Vector DB    │
│ port 5433   │  │  port 19530          │
│ Structured  │  │  Semantic search     │
│ hospital    │  │  (geography + KPI    │
│ data        │  │   resolution)        │
└─────────────┘  └──────────────────────┘
```

**LLM:** AWS Bedrock — Claude 3 Haiku is the primary LLM for all reasoning steps (NER, table selection, SQL generation, response formatting). Google Gemini `gemini-embedding-001` is used exclusively for producing vector embeddings stored in Milvus.

---

## Project Structure

```
13-6updatedui2/
│
├── app/                              ← Core application package
│   ├── agents/
│   │   └── hospital_agent.py         ← Entire 9-node pipeline, SupervisorAgent,
│   │                                    HospitalState, run_hospital_agent()
│   ├── config/
│   │   ├── bedrock_client.py         ← AWS Bedrock / Claude 3 Haiku (ACTIVE LLM)
│   │   ├── gemini_client.py          ← Google Gemini 2.0 Flash (available, not active)
│   │   ├── openrouter_client.py      ← Groq via OpenAI-compatible API (available, not active)
│   │   ├── embedding.py              ← Gemini embedding-001 for vector generation
│   │   └── database.py              ← SQLAlchemy engine for PostgreSQL
│   ├── tools/
│   │   ├── milvus_search.py          ← search_enum() and search_column() — vector search
│   │   └── milvus_tool.py            ← MilvusClient utility (debug/admin use)
│   ├── metadata/
│   │   ├── KPI_CATALOG.csv           ← KPI → table/column/aggregation reference
│   │   ├── RBAC_MAPPING.csv          ← Role → access scope reference
│   │   ├── SCHEMA_REGISTRY.csv       ← Database schema reference document
│   │   └── geography_mapping.csv     ← Geographic hierarchy reference
│   └── main.py                       ← Placeholder (unused)
│
├── data/                             ← Source CSV files for database seeding
│   ├── hospitals.csv
│   ├── doctors.csv
│   ├── departments.csv
│   ├── patient_visits.csv
│   ├── hospital_metrics.csv
│   └── users.csv
│
├── scripts/                          ← One-time setup and utility scripts
│   ├── load_postgres.py              ← Load all CSVs → PostgreSQL
│   ├── create_collections.py         ← Create Milvus collections
│   ├── ingest_metadata.py            ← Embed enum values → Milvus
│   ├── ingest_column_metadata.py     ← Embed KPI/column metadata → Milvus
│   ├── create_index.py               ← Create Milvus vector indexes
│   ├── rebuild_collections.py        ← Drop and recreate Milvus collections
│   ├── check_collections.py          ← Inspect Milvus collection contents
│   ├── debug_scores.py               ← Debug vector search scores
│   └── test_*.py                     ← Various component tests
│
├── api_server.py                     ← FastAPI server (port 8001)
├── streamlit_api_client.py           ← Streamlit chat UI
├── docker-compose.yml                ← Infrastructure: PostgreSQL, Milvus, Redis, MinIO, etcd, Attu
├── pyproject.toml                    ← Python dependencies (uv-managed)
├── .env                              ← API keys and config (not committed)
└── main.py                           ← Root stub
```

---

## Technology Stack

| Component | Technology | Version | Purpose |
|---|---|---|---|
| Primary LLM | AWS Bedrock (Claude 3 Haiku) | `anthropic.claude-3-haiku-20240307-v1:0` | NER, table selection, SQL generation, response formatting |
| Embeddings | Google Gemini embedding-001 | `gemini-embedding-001` | Vector generation for Milvus ingestion and search |
| Alternate LLM | Google Gemini 2.0 Flash | `gemini-2.0-flash` | Available — not wired to agent |
| Alternate LLM | Groq (OpenAI-compatible) | via `https://api.groq.com/openai/v1` | Available — not wired to agent |
| Vector Database | Milvus | v2.5.6 | Semantic search for geography and KPI resolution |
| Relational Database | PostgreSQL | v16 | All structured hospital data |
| Object Storage | MinIO | latest | Milvus blob storage backend |
| Metadata Coordination | etcd | v3.5.12 | Milvus cluster coordination |
| API Framework | FastAPI + Uvicorn | `>=0.136.3` | REST API with session management |
| Frontend | Streamlit | latest | Chat-based web UI |
| ORM | SQLAlchemy + psycopg2 | `>=2.0.50` | PostgreSQL queries |
| Data Processing | Pandas | `>=3.0.3` | CSV ingestion, query result handling |
| AWS SDK | boto3 | `>=1.43.36` | Bedrock API calls |
| Milvus Client | pymilvus | `>=3.0.0` | Vector DB operations |
| Containerization | Docker Compose | v3.9 | All infrastructure services |
| Milvus Admin UI | Attu | latest | Visual Milvus management (port 8000) |
| Package Manager | uv | latest | Python dependency management |
| Python | CPython | `>=3.14` | Runtime |

---

## Data Model

### PostgreSQL Tables

**`hospitals`** — Master hospital registry
```
hospital_id (VARCHAR), hospital_name (VARCHAR), city (VARCHAR),
state (VARCHAR), zone (VARCHAR)
```

**`departments`** — Department registry
```
dept_id (VARCHAR), department (VARCHAR)
```

**`doctors`** — Doctor registry
```
doctor_id (VARCHAR), doctor_name (VARCHAR), department (VARCHAR)
```

**`patient_visits`** — Individual patient visit records
```
visit_id (VARCHAR), patient_id (VARCHAR), patient_name (VARCHAR),
hospital (VARCHAR), department (VARCHAR), doctor (VARCHAR),
admission_date (DATE), discharge_date (DATE),
treatment_type (VARCHAR), bill_amount (FLOAT)
```

**`hospital_metrics`** — Monthly aggregated hospital KPI data
```
hospital (VARCHAR), month (VARCHAR), admissions (INTEGER),
discharges (INTEGER), revenue (FLOAT), occupancy_rate (FLOAT)
```

**`users`** — User accounts with RBAC metadata
```
user_id (VARCHAR), username (VARCHAR), role (VARCHAR),
zone (VARCHAR), state (VARCHAR), hospital (VARCHAR)
```

### Table Relationships
```
hospital_metrics.hospital   ←→  hospitals.hospital_name
patient_visits.hospital     ←→  hospitals.hospital_name
users.hospital              ←→  hospitals.hospital_name
patient_visits.department   ←→  departments.department
patient_visits.doctor       ←→  doctors.doctor_name
```

### Milvus Collections

**`hospital_enum_metadata`** — Geographic and categorical enum values
- Contains entries like `zone=South-A`, `hospital=Apollo Chennai`, `state=Tamil Nadu`
- Searched during Node 2 geography resolution

**`hospital_column_metadata`** — KPI and column metadata
- Contains entries like `table=hospital_metrics column=revenue`
- Searched during Node 3 KPI resolution for unknown/custom KPIs

---

## Agent Pipeline (9 Nodes)

The entire agent logic lives in `app/agents/hospital_agent.py`. The pipeline is a **sequential 9-node chain** — each node receives the `HospitalState` TypedDict, mutates it, and passes it to the next node.

### `HospitalState` — The Central State Object

```python
class HospitalState(TypedDict):
    # Input
    user_query: str
    current_user: str

    # Conversation memory (persists across turns)
    conversation_history: List[Dict[str, str]]   # [{role, content}, ...]
    entity_history: Dict[str, Any]               # last resolved entities

    # Node 1 outputs
    kpi: List[str]           # e.g. ["Revenue", "Admissions"]
    geography: str           # primary geography string
    hospital: str
    department: str
    time_period: str

    # Node 2 outputs
    resolved_filters: Dict   # e.g. {"zone": "South-A"} or {"hospital": "Apollo Chennai"}

    # Node 3 outputs
    granularity: List[Dict]  # e.g. [{"kpi": "Revenue", "table": "hospital_metrics", "column": "revenue"}]

    # Node 4 outputs
    selected_tables: List[str]

    # Node 5 outputs
    user_role: str
    rbac_filters: Dict       # injected into every SQL WHERE clause

    # Node 6–7 outputs
    sql_query: str
    validated_sql: str

    # Node 8 outputs
    result: List[Dict]       # rows from PostgreSQL, tagged with _kpi

    # Node 9 outputs
    final_response: str

    # Clarification control
    clarification_needed: bool
    clarification_context: Dict
    resume_from_node: str
```

### Node 1 — Rephrase + NER

**File:** `rephrase_ner_node()`  
**LLM:** Claude 3 Haiku

Extracts structured entities from the user query using few-shot prompted NER:
- `kpi` — always a list, e.g. `["Revenue", "Admissions"]`
- `geography` — zone, state, city, or hospital name; returned as a list for multi-geography queries
- `hospital` — specific hospital name
- `department` — department name
- `time_period` — month/period, normalized to canonical DB values (e.g. "jan" → "Jan")

**Entity inheritance:** Uses `entity_history` to resolve omitted entities in follow-up queries:
- New geography given, no KPI → inherits KPI from history
- New KPI + geography → no inheritance, full reset
- Pure follow-up (no new entities) → inherits both KPI and geography

Zone reconstruction guard: fixes split extractions like `geography="South"` + `hospital="B"` → `geography="South-B"`.

---

### Node 2 — Filter Resolution

**File:** `filter_resolution_node()`  
**Source of truth:** PostgreSQL (direct query), Milvus as fallback only

Resolves the geography string to a concrete filter dict `{field: value}`.

**Resolution priority (for each geography value):**
1. Exact hospital name match in PostgreSQL (case-insensitive normalized)
2. Exact zone match in PostgreSQL
3. Exact state match in PostgreSQL
4. Partial hospital name match
5. Partial zone match
6. Milvus semantic search — only accepted if score ≥ 0.80

**Ambiguous bare direction handling:** If user says "South" and multiple South zones exist (South-A, South-B), raises `ClarificationRequiredException` with the matching zones as options.

**Missing geography:** If no geography is provided, raises `ClarificationRequiredException` with a structured options list grouped into Zones, Hospitals, and States loaded directly from PostgreSQL.

---

### Node 3 — Granularity / KPI Resolution

**File:** `granularity_resolution_node()`

Resolves each KPI string to `{kpi, table, column}` using an inline Python catalog:

```python
KPI_CATALOG = {
    "admissions":    {"table": "hospital_metrics", "column": "admissions"},
    "discharges":    {"table": "hospital_metrics", "column": "discharges"},
    "revenue":       {"table": "hospital_metrics", "column": "revenue"},
    "occupancy_rate":{"table": "hospital_metrics", "column": "occupancy_rate"},
    "patients":      {"table": "patient_visits",   "column": "patient_id"},
    "doctors":       {"table": "doctors",          "column": "doctor_id"},
    # + normalized variants ...
}
```

Milvus `hospital_column_metadata` is only consulted for KPIs not in the catalog. Non-numeric columns are rejected. If no KPI is provided and none found in history, raises `ClarificationRequiredException` with available KPI options.

---

### Node 4 — Table Selection

**File:** `table_selection_node()`  
**LLM:** Claude 3 Haiku (via `SupervisorAgent.select_tables()`)

Passes user query, resolved KPI, resolved filters, and full schema metadata to the LLM, which returns the required tables. Post-processing guarantees:
- All KPI tables are included
- `hospitals` table is added whenever any geographic filter exists

---

### Node 5 — RBAC Enforcement

**File:** `rbac_node()`  
**Source:** PostgreSQL `users` table

Looks up the current user, sets `user_role` and `rbac_filters`:

| Role | rbac_filters | Cross-scope requests |
|---|---|---|
| Admin | `{}` | Allowed everywhere |
| Regional_Manager | `{zone: user.zone}` | `PermissionError` if different zone requested |
| Hospital_Manager | `{hospital: ..., zone: ...}` | `PermissionError` if different hospital/zone |
| Doctor | `{hospital: ..., zone: ...}` | `PermissionError` if different hospital/zone/state |
| Analyst | `{hospital: ..., zone: ...}` | `PermissionError` if different scope |

---

### Node 6 — SQL Generation (Cartesian Expansion)

**File:** `sql_generation_node()`

Builds the `(geography × KPI)` cartesian product — one SQL slot per pair. For a query like "show revenue and admissions for South-A and West-A", this creates 4 slots: (South-A, revenue), (South-A, admissions), (West-A, revenue), (West-A, admissions).

Each slot carries its resolved geo filters embedded in the granularity dict. Actual SQL construction is delegated entirely to Node 7's canonical rewrite (Node 6 only sets up the structure).

---

### Node 7 — SQL Validation & Canonical Rewrite

**File:** `sql_validation_node()`

**Always** builds guaranteed-correct SQL using a canonical template — the LLM output from Node 6 is safety-checked then discarded in favor of the canonical rewrite. This prevents aggregation errors and SQL injection.

Canonical SQL shape:
```sql
SELECT SUM(hm.revenue) AS revenue_total
FROM hospital_metrics hm
JOIN hospitals h ON hm.hospital = h.hospital_name
WHERE hm.month = 'Jan'
  AND h.zone = 'South-A'
```

Aggregation rules:
- `SUM` → revenue, admissions, discharges
- `AVG` → occupancy_rate

Forbidden keyword check: rejects any SQL containing `DROP`, `DELETE`, `TRUNCATE`, `INSERT`, `UPDATE`, `ALTER`, `EXEC`.

---

### Node 8 — Execute Query

**File:** `execute_query_node()`

Runs each validated SQL statement via `pandas.read_sql()` against PostgreSQL. Each result row is tagged with a `_kpi` label identifying which `(KPI, geography)` pair it belongs to. All results are merged into a single list. Errors per-query are captured and tagged without stopping the rest.

---

### Node 9 — Response Formatter

**File:** `response_formatter_node()`  
**LLM:** Claude 3 Haiku (via `SupervisorAgent.format_response()`)

Passes up to 20 result rows, the original query, user context, KPI info, and resolved filters to the LLM, which returns a concise plain-English summary (≤200 words). The response is appended to `conversation_history`.

---

## Workflow: Query to Response

```
User types query in Streamlit
        │
        │  POST /query {query, username, session_id}
        ▼
FastAPI /query endpoint
  ├── Load conversation_history + entity_history from SESSION_STORE (if session_id given)
  ├── Set CURRENT_USER = username in agent module
  └── Call run_hospital_agent(query, conversation_history, entity_history)
              │
              ▼
        Node 1: NER  ──────────────── Claude 3 Haiku
        Extracts: kpi[], geography[], hospital, department, time_period
        Merges with entity_history for follow-up context
              │
              ▼
        Node 2: Geography Resolution ─ PostgreSQL + Milvus fallback
        Resolves geography → {zone|hospital|state: value}
        ┌── Missing/ambiguous? ──► raise ClarificationRequiredException
        │                              FastAPI saves state to SESSION_STORE
        │                              Returns ClarificationResponse to UI
        │                              UI shows option buttons + custom input
        │                              User picks → POST /clarify
        │                              FastAPI resumes from Node 3
        └── Resolved → continue
              │
              ▼
        Node 3: KPI Resolution ──────── KPI catalog dict, Milvus fallback
        Resolves each KPI → {kpi, table, column}
        ┌── Missing KPI? ──────────► raise ClarificationRequiredException
        │                              (same flow as above, resumes from Node 4)
        └── Resolved → continue
              │
              ▼
        Node 4: Table Selection ──────── Claude 3 Haiku
        LLM picks required tables from schema context
              │
              ▼
        Node 5: RBAC ────────────────── PostgreSQL users table
        Fetches user role, builds rbac_filters
        PermissionError → 403 to UI
              │
              ▼
        Node 6: SQL Scaffolding
        Builds (geo × KPI) cartesian pairs
              │
              ▼
        Node 7: SQL Canonical Rewrite
        Builds guaranteed-correct SQL for each pair
        Safety keyword check
              │
              ▼
        Node 8: Execute ──────────────── PostgreSQL
        Runs all SQL statements, merges results
              │
              ▼
        Node 9: Format Response ──────── Claude 3 Haiku
        Plain-English summary ≤200 words
              │
              ▼
FastAPI returns QueryResponse
  {final_response, sql_query, result_data, conversation_history, entity_history, session_id}
        │
        ▼
Streamlit renders:
  ├── Assistant chat message (plain text)
  ├── "View SQL" expander (one or multiple queries)
  └── "View Data" expander (tabular results grouped by KPI)
```

---

## Clarification Flow

When the agent cannot resolve a geography or KPI, it raises `ClarificationRequiredException` instead of guessing. The full pipeline state is frozen and saved so execution can resume exactly where it left off.

```
Agent raises ClarificationRequiredException
  ├── prompt: "Please select a zone, hospital, or state to analyse:"
  ├── options: ["Zone: South-A", "Zone: South-B", ... "Hospital: Apollo Chennai", ...]
  ├── state: complete HospitalState snapshot
  ├── node: "filter_resolution_node"
  └── allow_custom_input: True

FastAPI catches exception:
  ├── Saves state to SESSION_STORE under a new UUID session_id
  └── Returns ClarificationResponse to Streamlit:
      {clarification_required: true, prompt, options, session_id, node, allow_custom_input}

Streamlit renders clarification UI:
  ├── Grouped buttons: 🗺️ Zones | 🏥 Hospitals | 📍 States
  ├── Each button click sends the full prefixed option ("Zone: South-A")
  └── Custom text input if allow_custom_input=True

User selects/types → POST /clarify {session_id, answer, conversation_history}

FastAPI /clarify endpoint:
  ├── Retrieves state from SESSION_STORE
  ├── Calls resume_from_clarification(state, answer, node)
  │     ├── filter_resolution_node → _resume_filter_resolution()
  │     │   Parses prefixed options, resolves to {field: value}
  │     └── granularity_resolution_node → _resume_granularity_resolution()
  │         Resolves typed/selected KPI against catalog
  ├── Continues pipeline from the node AFTER the clarification node
  └── Returns QueryResponse (or another ClarificationResponse if needed)
```

**Option format:** Geography options carry prefixes (`Zone: `, `Hospital: `, `State: `) so the resume handler can strip them and resolve correctly regardless of index position.

**Session TTL:** Clarification sessions expire after 30 minutes of inactivity.

---

## RBAC System

Access control is enforced in Node 5 against the PostgreSQL `users` table. Every generated SQL query includes `rbac_filters` in its WHERE clause — users can never retrieve data outside their scope, regardless of what they ask.

### Role Definitions

| Role | Data Access | rbac_filters Applied |
|---|---|---|
| `Admin` | All zones, all hospitals, all states | None (unrestricted) |
| `Regional_Manager` | Own zone only | `WHERE h.zone = '{user.zone}'` |
| `Hospital_Manager` | Own hospital + zone | `WHERE h.hospital_name = '...' AND h.zone = '...'` |
| `Doctor` | Own hospital + zone + state | Same as Hospital_Manager |
| `Analyst` | Own hospital + zone | Same as Hospital_Manager |

### Cross-Scope Request Handling

If a user with `Regional_Manager` role queries for a different zone, the agent raises `PermissionError` with a descriptive message:

```
Access Denied. You do not have permission to access 'North-A' region data.
Your access is restricted to Region: South-B
```

The FastAPI layer converts `PermissionError` to HTTP 403. The Streamlit UI displays it as a red "⛔ Access Denied" message.

### RBAC in SQL

RBAC filters are injected by Node 7's canonical SQL rewrite. An `Admin` user's query:
```sql
SELECT SUM(hm.revenue) AS revenue_total
FROM hospital_metrics hm
JOIN hospitals h ON hm.hospital = h.hospital_name
WHERE h.zone = 'South-A'
```

The same query for a `Regional_Manager` with zone `South-B`:
```sql
SELECT SUM(hm.revenue) AS revenue_total
FROM hospital_metrics hm
JOIN hospitals h ON hm.hospital = h.hospital_name
WHERE h.zone = 'South-A'      -- from resolved_filters (would raise PermissionError before this)
  AND h.zone = 'South-B'      -- from rbac_filters
```

(The PermissionError in Node 5 prevents mismatched zone queries from reaching SQL generation.)

---

## Vector Search (Milvus)

Milvus is used for **semantic disambiguation** — resolving fuzzy geography strings and unknown KPI names to canonical database values. It is intentionally used as a *fallback* only; PostgreSQL exact/partial string matches take priority.

### Collections

**`hospital_enum_metadata`**
- Stores: `zone=South-A`, `state=Tamil Nadu`, `hospital=Apollo Chennai`, `department=Cardiology`, `role=Admin`
- Used by: Node 2 (`search_enum()`) when PostgreSQL matching fails
- Acceptance threshold: score ≥ 0.80

**`hospital_column_metadata`**
- Stores: `table=hospital_metrics column=revenue`, `table=patient_visits column=patient_id`
- Used by: Node 3 (`search_column()`) for custom/unknown KPI names not in the catalog
- Acceptance threshold: score ≥ 0.75

### Search Functions (`app/tools/milvus_search.py`)

```python
search_enum(query: str, top_k: int = 3)    # searches hospital_enum_metadata
search_column(query: str, top_k: int = 3)  # searches hospital_column_metadata
```

Both use **cosine similarity** with `IVF_FLAT` index, nprobe=10. Vectors are generated at search time using `get_embedding()` from `app/config/embedding.py` (Gemini `gemini-embedding-001`).

### SupervisorAgent Candidate Evaluation

Before accepting a Milvus result, `SupervisorAgent.evaluate_candidates()` applies rule-based pre-checks:

1. **Exact normalised match** → `auto_select` immediately (no LLM call needed)
2. **Top score ≥ 0.80 AND gap ≥ 0.04** between top-2 candidates → `auto_select`
3. **Single strong candidate ≥ 0.85** → `auto_select`
4. **Ambiguous (scores within 0.03)** → `clarify` (ask user)
5. **No candidate > 0.50** → `reject`

---

## KPI Catalog

The KPI catalog maps user-facing metric names to specific database columns and aggregation functions. The runtime catalog is an inline Python dict in `app/agents/hospital_agent.py` (the `app/metadata/KPI_CATALOG.csv` file is the reference document).

| KPI Name | Table | Column | Aggregation |
|---|---|---|---|
| Revenue | hospital_metrics | revenue | SUM |
| Admissions | hospital_metrics | admissions | SUM |
| Discharges | hospital_metrics | discharges | SUM |
| Occupancy Rate | hospital_metrics | occupancy_rate | AVG |
| Patients / Patient Count | patient_visits | patient_id | COUNT |
| Doctors / Doctor Count | doctors | doctor_id | COUNT |

**Multi-KPI:** A single query can request multiple KPIs. The agent resolves them all, runs one SQL per (geography × KPI) combination, and presents the results in grouped data tables.

**Multi-geography:** A single query can reference multiple geographies (e.g. "South-A and West-A"). The cartesian product of (geographies × KPIs) is computed — each pair gets its own SQL and result row.

---

## Multi-Turn Conversation Memory

The agent maintains two persistence objects that survive across queries within a session:

### `conversation_history`
A list of `{role, content}` dicts representing the full chat. The last 6 turns are injected into every LLM prompt for context. Grows throughout the session.

### `entity_history`
A dict tracking the last resolved value for each entity type:
```python
entity_history = {
    "kpi":                ["Revenue"],
    "geography":          "South-A",
    "resolved_geography": "South-A",
    "kpi_table":          "hospital_metrics",
    "kpi_column":         "revenue",
    "hospital":           None,
    "department":         None,
    "time_period":        "Jan",
}
```

### Inheritance Rules (Node 1)

| Current Query Has | KPI Inherited? | Geography Inherited? |
|---|---|---|
| New KPI + new geography | No | No |
| New KPI, no geography | No | No |
| New geography, no KPI | Yes (from history) | No (use new) |
| No KPI, no geography (pure follow-up) | Yes | Yes |

These rules prevent context bleeding when the user switches topics while enabling natural follow-ups like "what about West-A?" after asking about revenue in South-A.

### Session Storage in FastAPI

```python
SESSION_STORE: Dict[str, Dict] = {}
```

Two session types co-exist in the same store:
- **Conversation sessions** — hold `conversation_history` + `entity_history`, keyed by the `session_id` returned to the Streamlit client
- **Clarification sessions** — hold the full `HospitalState` snapshot + `node`, used to resume the pipeline

Both expire after **30 minutes** of inactivity.

---

## API Reference

Base URL: `http://localhost:8001`  
Interactive docs: `http://localhost:8001/docs`

### `POST /query`

Submit a natural-language query.

**Request:**
```json
{
  "query": "Show revenue for South-A zone in January",
  "username": "david",
  "session_id": "optional-uuid-for-continuing-conversation"
}
```

**Response (complete answer):**
```json
{
  "clarification_required": false,
  "final_response": "The total revenue for the South-A zone in January was ₹4,250,000...",
  "sql_query": "SELECT SUM(hm.revenue) AS revenue_total FROM hospital_metrics hm JOIN hospitals h ...",
  "result_data": [{"revenue_total": 4250000.0, "_kpi": "Revenue"}],
  "conversation_history": [{"role": "user", "content": "..."}, ...],
  "entity_history": {"kpi": ["Revenue"], "geography": "South-A", ...},
  "session_id": "abc123-..."
}
```

**Response (clarification needed):**
```json
{
  "clarification_required": true,
  "prompt": "Please select a zone, hospital, or state to analyse:",
  "options": ["Zone: South-A", "Zone: South-B", "Hospital: Apollo Chennai", ...],
  "session_id": "xyz789-...",
  "node": "filter_resolution_node",
  "allow_custom_input": true
}
```

**Errors:**
- `403` — RBAC permission denied
- `500` — Agent execution error

---

### `POST /clarify`

Resume agent execution after a clarification response.

**Request:**
```json
{
  "session_id": "xyz789-...",
  "answer": "Zone: South-A",
  "conversation_history": [...]
}
```

`answer` can be:
- A prefixed option text: `"Zone: South-A"`, `"Hospital: Apollo Chennai"`
- A 1-based index string: `"2"`
- A custom typed value: `"South-B"`

**Response:** Same shape as `/query` — either `QueryResponse` or another `ClarificationResponse`.

---

### `GET /health`

```json
{"status": "healthy", "timestamp": "2026-06-24T10:30:00.123456"}
```

### `GET /status`

```json
{"status": "running", "active_sessions": 3, "timestamp": "2026-06-24T10:30:00.123456"}
```

---

## Setup & Installation

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) — for all infrastructure services
- [uv](https://docs.astral.sh/uv/getting-started/installation/) — Python package manager
- AWS account with Bedrock access enabled for `anthropic.claude-3-haiku-20240307-v1:0` in `us-east-1`
- Google AI API key for Gemini embeddings
- AWS CLI configured (`aws configure`) or IAM role with Bedrock permissions

### 1. Clone and install dependencies

```bash
git clone <repo-url>
cd 13-6updatedui2
uv sync
```

### 2. Configure environment variables

Create a `.env` file at the project root:

```env
# Google Gemini (for embeddings)
GEMINI_API_KEY=your_gemini_api_key_here

# Groq (optional — alternate LLM, not active by default)
GROQ_API_KEY=your_groq_api_key_here

# AWS credentials are read from ~/.aws/credentials via boto3
# OR set these environment variables:
# AWS_ACCESS_KEY_ID=...
# AWS_SECRET_ACCESS_KEY=...
# AWS_DEFAULT_REGION=us-east-1
```

### 3. Start infrastructure services

```bash
docker-compose up -d
```

This starts:
| Service | Port | Purpose |
|---|---|---|
| PostgreSQL | 5433 | Hospital data |
| Milvus | 19530 | Vector search |
| MinIO | 9000, 9001 | Milvus storage |
| etcd | 2379 | Milvus coordination |
| Redis | 6379 | Available (not wired to agent) |
| Attu | 8000 | Milvus admin UI |

Wait ~30 seconds for Milvus to fully initialize before proceeding.

---

## Data Ingestion Pipeline

Run these scripts once in order to populate the databases:

### Step 1 — Load PostgreSQL

```bash
uv run python scripts/load_postgres.py
```

Loads all 6 CSV files from `data/` into PostgreSQL tables.

### Step 2 — Create Milvus Collections

```bash
uv run python scripts/create_collections.py
```

Creates `hospital_enum_metadata` and `hospital_column_metadata` collections with the correct vector dimension and schema.

### Step 3 — Ingest Enum Metadata (Geography + Categorical Values)

```bash
uv run python scripts/ingest_metadata.py
```

Reads distinct zones, states, hospital names, departments, and roles from PostgreSQL. Generates embeddings via Gemini `gemini-embedding-001` and inserts into `hospital_enum_metadata`.

### Step 4 — Ingest Column Metadata (KPI/Column Descriptions)

```bash
uv run python scripts/ingest_column_metadata.py
```

Embeds KPI and column descriptions and inserts into `hospital_column_metadata`.

### Step 5 — Create Vector Indexes

```bash
uv run python scripts/create_index.py
```

Creates `IVF_FLAT` cosine similarity indexes on both collections.

### Verify

```bash
uv run python scripts/check_collections.py
```

---

## Running the System

After completing setup and data ingestion, start the two application processes.

### Option A — Automated (Windows)

```bat
start_all.bat
```

### Option B — Manual (two terminal windows)

**Terminal 1 — FastAPI backend:**
```bash
uv run python api_server.py
```
Server starts at `http://localhost:8001`. Confirm with: `http://localhost:8001/health`

**Terminal 2 — Streamlit frontend:**
```bash
uv run streamlit run streamlit_api_client.py
```
UI opens at `http://localhost:8501`

### Option C — Terminal-only (no UI)

Run the agent directly in a REPL:
```bash
uv run python app/agents/hospital_agent.py
```
Prompts for username, then accepts natural-language queries in a loop.

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | Yes | Google AI API key for `gemini-embedding-001` embeddings |
| `GROQ_API_KEY` | No | Groq API key (alternate LLM, not active by default) |
| `AWS_ACCESS_KEY_ID` | If not using AWS CLI | AWS access key for Bedrock |
| `AWS_SECRET_ACCESS_KEY` | If not using AWS CLI | AWS secret key |
| `AWS_DEFAULT_REGION` | If not using AWS CLI | Must be `us-east-1` for the configured Claude model |

**Database connection strings are hardcoded** to match Docker Compose defaults:
- PostgreSQL: `postgresql+psycopg2://hospital_user:hospital_pass@localhost:5433/hospital_db`
- Milvus: `localhost:19530`

---

## Known Users & Roles

The system ships with these pre-seeded users (from `data/users.csv`):

| Username | Role | Access Scope |
|---|---|---|
| `david` | Admin | All hospitals, all zones |
| `jai` | Hospital_Manager | Apollo Chennai |
| `ram` | Regional_Manager | South zone |
| `kumar` | Doctor | Apollo Chennai |
| `priya` | Doctor | Apollo Madurai |
| `suresh` | Analyst | Apollo Mumbai |
| `anitha` | Hospital_Manager | Apollo Pune |
| `ravi` | Regional_Manager | North zone |
| `meena` | Doctor | Apollo Delhi |
| `arun` | Analyst | Apollo Kolkata |

Password/auth: the system uses username-only login. RBAC enforcement happens server-side via the `users` table.

---

## Sample Queries

These queries work out-of-the-box with the seeded data:

```
Show revenue for South-A zone in January
How many admissions in North-A zone?
Total discharges for Apollo Bangalore
Revenue and occupancy rate for Tamil Nadu state
Show revenue, admissions and discharges for East-A zone
What was the revenue in West-A zone last month?
Compare admissions between South-A and West-A zones
Show all KPIs for Apollo Chennai
How many patients visited Apollo Madurai?
```

### Multi-KPI Query Example

Query: `"Show revenue and admissions for West-A zone in January"`

The agent resolves this to 2 SQL statements:
```sql
SELECT SUM(hm.revenue) AS revenue_total
FROM hospital_metrics hm
JOIN hospitals h ON hm.hospital = h.hospital_name
WHERE hm.month = 'Jan' AND h.zone = 'West-A';

SELECT SUM(hm.admissions) AS admissions_total
FROM hospital_metrics hm
JOIN hospitals h ON hm.hospital = h.hospital_name
WHERE hm.month = 'Jan' AND h.zone = 'West-A';
```

Results are merged and presented in a grouped data table with one section per KPI.

### Multi-Geography Query Example

Query: `"Show revenue for South-A and West-A zones"`

Generates one SQL per geography:
```sql
SELECT SUM(hm.revenue) AS revenue_total
FROM hospital_metrics hm JOIN hospitals h ...
WHERE h.zone = 'South-A';

SELECT SUM(hm.revenue) AS revenue_total
FROM hospital_metrics hm JOIN hospitals h ...
WHERE h.zone = 'West-A';
```

---

## Troubleshooting

### Milvus not ready
If scripts fail with connection errors right after `docker-compose up`, wait 30–60 seconds and retry. Milvus takes time to initialize etcd and MinIO.

### AWS Bedrock 403 / access denied
Ensure Bedrock model access is enabled in the AWS console for `anthropic.claude-3-haiku-20240307-v1:0` in region `us-east-1`. Run `aws sts get-caller-identity` to confirm credentials are configured.

### "Session not found or expired"
Clarification sessions expire after 30 minutes. Start a new query.

### Milvus search returning wrong geography
Re-run the ingestion scripts to refresh embeddings:
```bash
uv run python scripts/rebuild_collections.py
uv run python scripts/ingest_metadata.py
uv run python scripts/ingest_column_metadata.py
uv run python scripts/create_index.py
```

### PostgreSQL connection refused
Confirm Docker is running and the container is healthy:
```bash
docker ps
docker logs hospital_postgres
```

---

## Development Notes

- **Adding a new KPI:** Add to the `KPI_CATALOG` dict in `app/agents/hospital_agent.py` (Nodes 3 and the `_resume_granularity_resolution` function). Re-ingest column metadata into Milvus if you want fuzzy matching.
- **Adding a new hospital/zone:** Add rows to `data/hospitals.csv`, re-run `load_postgres.py` and `ingest_metadata.py`.
- **Switching LLMs:** Change `call_llm()` in `hospital_agent.py` to call `gemini_client` or `openrouter_client` instead of `bedrock_client`. The client interfaces accept the same `prompt` and `system` arguments.
- **Extending RBAC:** Add new roles to the `users` table and add handling in Node 5's `rbac_node()` function.
- **Redis:** Included in `docker-compose.yml` and the `redis` Python package is installed but not connected to the agent. It can be used for shared session storage in a multi-process deployment.

---

*Built with AWS Bedrock (Claude 3 Haiku), Google Gemini Embeddings, Milvus, PostgreSQL, FastAPI, and Streamlit.*
