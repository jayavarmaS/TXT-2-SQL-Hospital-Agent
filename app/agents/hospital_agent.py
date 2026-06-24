import sys
from pathlib import Path
import pandas as pd
import json
import re
from typing import TypedDict, Optional, List, Dict, Any

from sqlalchemy import create_engine
from pymilvus import connections, Collection

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.tools.milvus_search import search_enum, search_column
from app.config.bedrock_client import call_bedrock

global CURRENT_USER
CURRENT_USER = "none"

DATABASE_URL = (
    "postgresql+psycopg2://hospital_user:hospital_pass@localhost:5433/hospital_db"
)

# =====================================================
# CLARIFICATION EXCEPTION
# =====================================================

class ClarificationRequiredException(Exception):
    """
    Raised when the Hospital Agent needs user clarification.
    Contains the question, options, complete state snapshot,
    and allow_custom_input flag so the user can also type a value.
    """
    def __init__(
        self,
        prompt: str,
        options: List[str],
        state: "HospitalState",
        node: str,
        allow_custom_input: bool = True,
    ):
        self.prompt = prompt
        self.options = options
        self.state = state
        self.node = node
        self.allow_custom_input = allow_custom_input
        super().__init__(f"Clarification needed at {node}: {prompt}")


# =====================================================
# STATE
# =====================================================

class HospitalState(TypedDict):

    user_query: str
    current_user: Optional[str]

    # Conversation Memory
    conversation_history: List[Dict[str, str]]
    entity_history: Dict[str, Any]

    # Node 1 – NER
    rephrased_query: Optional[str]
    # kpi is now a list to support multiple KPIs in one query
    kpi: Optional[Any]          # str | List[str]
    geography: Optional[str]
    hospital: Optional[str]
    department: Optional[str]
    time_period: Optional[str]

    # Node 2 – Filter Resolution
    resolved_filters: Dict

    # Node 3 – Granularity / KPI Resolution
    # granularity is now a list of dicts to support multi-KPI
    granularity: Optional[Any]  # Dict | List[Dict]

    # Node 4 – Table Selection
    selected_tables: List[str]

    # Node 5 – RBAC
    user_role: Optional[str]
    rbac_filters: Dict

    # Node 6 – SQL Generation
    sql_query: Optional[str]

    # Node 7 – SQL Validation
    validated_sql: Optional[str]

    # Node 8 – Execution
    result: Optional[List]

    # Node 9 – Response
    final_response: Optional[str]

    # Supervisor
    clarification_needed: bool
    clarification_context: Optional[Dict]
    resume_from_node: Optional[str]
    pending_hits: Optional[List]
    workflow_complete: bool


# =====================================================
# LLM HELPER
# =====================================================

def call_llm(
    prompt: str,
    system: str = "",
    temperature: float = 0,
) -> str:
    return call_bedrock(
        prompt=prompt,
        system=system,
        temperature=temperature,
        max_tokens=1024,
    )


def parse_json_response(text: str) -> Dict:
    """Strip markdown fences and parse JSON safely."""
    clean = re.sub(r"```(?:json)?", "", text).replace("```", "").strip()
    result = json.loads(clean)
    if isinstance(result, dict) and result.get("selected_index") == 0:
        result["selected_index"] = 1
    return result


def _extract_sql_from_response(raw: Optional[str]) -> Optional[str]:
    """Robustly extract a plain SQL string from LLM output."""
    if not raw:
        return raw

    raw = raw.strip()
    raw = re.sub(r"```(?:sql)?", "", raw, flags=re.IGNORECASE).replace("```", "").strip()
    raw = re.sub(r"^(?:json|sql)\s*(?=\{)", "", raw, flags=re.IGNORECASE).strip()

    if raw.startswith("{"):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                for key in ("sql_query", "sql", "query"):
                    if key in parsed and isinstance(parsed[key], str):
                        return parsed[key].strip()
        except (json.JSONDecodeError, ValueError):
            pass

        m = re.search(
            r'"sql(?:_query)?"\s*:\s*"((?:[^"\\]|\\.)+)"',
            raw,
            re.DOTALL | re.IGNORECASE,
        )
        if m:
            return m.group(1).replace('\\"', '"').replace("\\n", "\n").strip()

    return raw


# =====================================================
# SCHEMA METADATA RETRIEVAL
# =====================================================

def get_schema_metadata() -> str:
    engine = create_engine(DATABASE_URL)
    schema_query = """
        SELECT table_name, column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
        ORDER BY table_name, ordinal_position;
    """
    try:
        df = pd.read_sql(schema_query, engine)
        schema_lines = []
        for table, group in df.groupby("table_name"):
            cols = ", ".join(
                f"{row.column_name} ({row.data_type})"
                for _, row in group.iterrows()
            )
            schema_lines.append(f"  {table}: {cols}")
        return "\n".join(schema_lines)
    except Exception as e:
        return f"Schema retrieval error: {e}"


def get_schema_structure() -> Dict[str, List[str]]:
    engine = create_engine(DATABASE_URL)
    schema_query = """
        SELECT table_name, column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
        ORDER BY table_name, ordinal_position;
    """
    df = pd.read_sql(schema_query, engine)
    structure: Dict[str, List[str]] = {}
    for table, group in df.groupby("table_name"):
        structure[table] = [row.column_name for _, row in group.iterrows()]
    return structure


def get_table_relationships() -> str:
    return """
Known table relationships:
  hospital_metrics.hospital = hospitals.hospital_name
  patient_visits.hospital = hospitals.hospital_name
  users.hospital = hospitals.hospital_name
  patient_visits.department = departments.department
  patient_visits.doctor = doctors.doctor_name
"""


def normalize_time_period(raw_value: Optional[str]) -> Optional[str]:
    if not raw_value:
        return None

    raw = raw_value.strip().lower()
    canonical = {
        "jan": "Jan", "january": "Jan",
        "feb": "Feb", "february": "Feb",
        "mar": "Mar", "march": "Mar",
        "apr": "Apr", "april": "Apr",
        "may": "May",
        "jun": "Jun", "june": "Jun",
        "jul": "Jul", "july": "Jul",
        "aug": "Aug", "august": "Aug",
        "sep": "Sep", "sept": "Sep", "september": "Sep",
        "oct": "Oct", "october": "Oct",
        "nov": "Nov", "november": "Nov",
        "dec": "Dec", "december": "Dec",
    }.get(raw)

    engine = create_engine(DATABASE_URL)
    values = pd.read_sql(
        "SELECT DISTINCT month FROM hospital_metrics ORDER BY month;",
        engine,
    )
    month_values = [str(x).strip() for x in values["month"].tolist() if x is not None]

    if canonical and canonical in month_values:
        return canonical

    for existing in month_values:
        if existing.strip().lower() == raw:
            return existing

    if canonical:
        for existing in month_values:
            if existing.strip().lower() == canonical.lower():
                return existing

    for existing in month_values:
        if existing.strip().lower().startswith(raw[:3]):
            return existing

    return raw_value


# =====================================================
# SUPERVISOR AGENT
# =====================================================

class SupervisorAgent:
    """
    Central controller for workflow orchestration, clarification handling,
    decision management, and conversation memory across multiple turns.
    """

    def __init__(self):
        self.system_prompt = """
You are the Hospital Analytics Supervisor Agent.
Your responsibilities:
1. Orchestrate the analytics workflow.
2. Evaluate Milvus candidate matches and decide: auto-select, ask the user for
   clarification, or reject ambiguous matches.
3. Generate clarification options dynamically based on available candidates.
4. Maintain conversation memory and entity history for follow-up questions.
5. Route execution back to the correct node after clarification.
6. Make all workflow decisions using reasoning — never rely on hardcoded rules.

Always respond in valid JSON only. No prose outside the JSON object.
"""

    # --------------------------------------------------
    # DECISION: evaluate Milvus candidates
    # --------------------------------------------------

    def evaluate_candidates(
        self,
        entity_type: str,
        user_value: str,
        candidates: List[Dict],
        conversation_history: List[Dict],
    ) -> Dict:
        def _norm(s: str) -> str:
            return s.lower().replace("-", "").replace(" ", "").strip()

        user_norm = _norm(user_value)

        if candidates:
            top       = candidates[0]
            top_score = top["score"]
            top_text  = top["text"]
            top_value = top_text.split("=", 1)[-1]

            if _norm(top_value) == user_norm:
                print(f"[PRE-CHECK] Exact match → auto_select '{top_text}' (score={top_score:.4f})")
                return {
                    "decision":        "auto_select",
                    "selected_index":  1,
                    "reason":          f"Exact normalised match for user input '{user_value}'",
                }

            if len(candidates) >= 2:
                gap = top_score - candidates[1]["score"]
                if top_score >= 0.80 and gap >= 0.04:
                    print(f"[PRE-CHECK] High-score gap match → auto_select '{top_text}'")
                    return {
                        "decision":        "auto_select",
                        "selected_index":  1,
                        "reason":          f"Top score {top_score:.4f} with gap {gap:.4f}",
                    }
            elif top_score >= 0.85:
                print(f"[PRE-CHECK] Single strong candidate → auto_select '{top_text}'")
                return {
                    "decision":        "auto_select",
                    "selected_index":  1,
                    "reason":          f"Single candidate with high score {top_score:.4f}",
                }

        candidate_text = "\n".join(
            f"  {i+1}. text={c['text']}  score={round(c['score'], 4)}"
            for i, c in enumerate(candidates)
        )
        history_text = json.dumps(conversation_history[-6:], indent=2)

        prompt = f"""
Entity Type   : {entity_type}
User Input    : {user_value}
Recent History: {history_text}

Milvus Candidates:
{candidate_text}

Scoring rules:
1. Substring match (either way) → auto_select.
2. Top score ≥ 0.80 AND gap ≥ 0.04 → auto_select.
3. clarify only when two+ candidates are genuinely ambiguous (scores within 0.03).
4. reject only when NO candidate score > 0.50.

Return JSON:
{{
  "decision"              : "auto_select" | "clarify" | "reject",
  "selected_index"        : <1-based int, only for auto_select>,
  "reason"                : "<brief explanation>",
  "clarification_message" : "<polite question, only when decision=clarify>",
  "options"               : [<list of option strings, only when decision=clarify>]
}}
"""
        raw = call_llm(prompt, system=self.system_prompt)
        return parse_json_response(raw)


    # --------------------------------------------------
    # TABLE SELECTION — fully LLM-driven
    # --------------------------------------------------

    def select_tables(
        self,
        granularity: Any,
        resolved_filters: Dict,
        schema_metadata: str,
        user_query: str,
    ) -> List[str]:
        prompt = f"""
User Query       : {user_query}
Resolved KPI     : {json.dumps(granularity)}
Resolved Filters : {json.dumps(resolved_filters)}

Database Schema:
{schema_metadata}

Which tables are required to answer this query?
Return JSON:
{{
  "tables" : ["table1", "table2", ...],
  "reason" : "<brief explanation>"
}}
"""
        raw = call_llm(prompt, system=self.system_prompt)
        result = parse_json_response(raw)
        return result.get("tables", [])

    # --------------------------------------------------
    # SQL GENERATION — LLM with schema context
    # --------------------------------------------------

    def generate_sql(
        self,
        user_query: str,
        granularity: Dict,
        resolved_filters: Dict,
        rbac_filters: Dict,
        user_role: str,
        selected_tables: List[str],
        schema_metadata: str,
        conversation_history: List[Dict],
    ) -> str:
        history_text = json.dumps(conversation_history[-6:], indent=2)
        relationships = get_table_relationships()

        prompt = f"""
You are a SQL generation expert for a hospital analytics database.

User Query          : {user_query}
Resolved KPI        : {json.dumps(granularity)}
Resolved Filters    : {json.dumps(resolved_filters)}
RBAC Role           : {user_role}
RBAC Constraints    : {json.dumps(rbac_filters)}
Selected Tables     : {json.dumps(selected_tables)}
Recent Conversation : {history_text}

Database Schema:
{schema_metadata}

{relationships}

Rules:
1. Respect RBAC constraints strictly.
2. Use only selected tables and columns present in the schema.
3. Apply all resolved filters and RBAC filters in WHERE clause.
4. For geography filters use hospitals.zone; join hospital_metrics hm to hospitals h on hm.hospital = h.hospital_name.
5. Use resolved filter values EXACTLY as provided — no reformatting.
6. Generate filters ONLY from resolved_filters and rbac_filters.
7. Every WHERE condition must be traceable to resolved_filters OR rbac_filters.
8. Never invent new WHERE conditions.

OUTPUT FORMAT: Return ONLY the raw SQL. First character must be SELECT or WITH.
"""
        sql = call_llm(prompt, system=self.system_prompt)
        return sql

    # --------------------------------------------------
    # FORMAT RESPONSE
    # --------------------------------------------------

    def format_response(
        self,
        user_query: str,
        result: Any,
        state: "HospitalState",
    ) -> str:

        prompt = f"""
User Query : {user_query}
User       : {state.get("current_user")}
Role       : {state.get("user_role")}
KPI        : {state.get("kpi")}
Resolved Filters : {json.dumps(state.get("resolved_filters", {}), indent=2)}
Result     : {json.dumps(result, indent=2)}

Create a concise hospital analytics response.
Rules:
1. Do NOT return JSON.
2. Use plain English.
3. Summarize findings. Mention KPI values, hospitals/cities if present, totals.
4. Keep response under 200 words.
"""
        return call_llm(prompt, temperature=0.3)


# Singleton supervisor used across all nodes
SUPERVISOR = SupervisorAgent()


# =====================================================
# NODE 1 — REPHRASE + NER
# Multi-KPI aware: extracts list of KPIs when user asks for multiple
# =====================================================

def rephrase_ner_node(state: HospitalState) -> HospitalState:

    print("\n" + "=" * 80)
    print("NODE 1 : REPHRASE + NER")
    print("=" * 80)

    query       = state["user_query"]
    history     = state.get("conversation_history", [])
    entity_hist = state.get("entity_history", {})

    history_text = json.dumps(history[-6:],  indent=2)
    entity_text  = json.dumps(entity_hist,   indent=2)

    prompt = f"""
You are a Hospital Analytics NER Agent.

Recent Conversation: {history_text}
Entity History     : {entity_text}

Extract from the current query:
1. kpi        — one OR multiple KPIs. Always return as a JSON list, e.g. ["Revenue", "Admissions"].
2. geography  — zone(s), state(s), city(ies), or hospital name(s).
                If multiple geographies are mentioned (e.g. "South A and West A"),
                return ALL of them as a JSON list, e.g. ["South A", "West A"].
                If only one, still return as a list: ["South-B"].
3. hospital   — specific hospital name only (NOT a zone suffix letter)
4. department
5. time_period

IMPORTANT:
- Extract EXACT values from the query — do NOT modify them.
- Always return kpi and geography as JSON lists (even if only one item).
- Use null for fields not mentioned and not inferrable from history.
- Use history to resolve omitted entities.

Return ONLY valid JSON.

Current Query: {query}

Examples:
{{
    "kpi"        : ["Revenue", "Admissions"],
    "geography"  : ["South-B"],
    "hospital"   : null,
    "department" : null,
    "time_period": "January"
}}
{{
    "kpi"        : ["Discharges"],
    "geography"  : ["South A", "West A"],
    "hospital"   : null,
    "department" : null,
    "time_period": null
}}
{{
    "kpi"        : ["Revenue"],
    "geography"  : null,
    "hospital"   : "Apollo Chennai",
    "department" : null,
    "time_period": null
}}
"""

    raw = call_llm(prompt)
    print("\nNER Raw Response:", raw)

    try:
        ner = parse_json_response(raw)

        # ── Normalise kpi to always be a list ──────────────────────────────
        raw_kpi = ner.get("kpi")
        if raw_kpi is None:
            ner["kpi"] = []
        elif isinstance(raw_kpi, str):
            ner["kpi"] = [raw_kpi]
        else:
            ner["kpi"] = [k for k in raw_kpi if k]  # filter out nulls

        # ── Normalise geography to always be a list ─────────────────────────
        raw_geo = ner.get("geography")
        if raw_geo is None:
            geo_list = []
        elif isinstance(raw_geo, str):
            geo_list = [raw_geo] if raw_geo.strip() else []
        else:
            geo_list = [g for g in raw_geo if g]  # filter out nulls

        # Zone reconstruction guard — for each geo value, fix "South"+"B"→"South-B"
        # (only applies when hospital field contains a single letter suffix)
        _DIRECTIONS = {"south", "north", "east", "west"}
        _hosp = (ner.get("hospital") or "").strip()
        fixed_geo_list = []
        for _geo in geo_list:
            _geo = _geo.strip()
            if (
                _geo.lower() in _DIRECTIONS
                and len(_hosp) == 1
                and _hosp.isalpha()
            ):
                fixed = f"{_geo.capitalize()}-{_hosp.upper()}"
                print(f"[NER FIX] Reconstructed zone: {fixed}")
                fixed_geo_list.append(fixed)
                ner["hospital"] = None
            else:
                fixed_geo_list.append(_geo)
        geo_list = fixed_geo_list

        # Store the primary geography (first in list) for single-geography flow
        # and store the full list for multi-geography expansion in Node 2
        if geo_list:
            ner["geography"] = geo_list[0]         # primary geography for Node 2
            state["_geo_list"] = geo_list           # full list for multi-geo expansion
        else:
            ner["geography"] = None
            state["_geo_list"] = []

        if ner.get("time_period"):
            ner["time_period"] = normalize_time_period(ner["time_period"])

        # ── Merge with entity history ───────────────────────────────────────
        # Rules:
        #  - Current turn's extracted values ALWAYS win over history.
        #  - History is inherited ONLY when the current query extracted null AND
        #    the conversation has prior turns (follow-up context).
        #  - When a user switches geography OR KPI, history must NOT bleed in.
        #  - Geography is NOT inherited when the current query has a new KPI
        #    (different topic → different context).

        has_prior_turns = len(history) > 0

        # KPI merge
        if ner["kpi"]:
            state["kpi"] = ner["kpi"]
            entity_hist["kpi"] = ner["kpi"]
        elif has_prior_turns and entity_hist.get("kpi") and not geo_list:
            # Only inherit KPI if no new geography given (pure follow-up)
            inherited = entity_hist["kpi"]
            state["kpi"] = inherited if isinstance(inherited, list) else [inherited]
            print(f"[NER] Inheriting KPI from history: {state['kpi']}")

        # Geography merge
        if geo_list:
            # Current query has explicit geography — always use it, never inherit
            state["geography"] = geo_list[0]
            entity_hist["geography"] = geo_list[0]
        elif has_prior_turns and entity_hist.get("geography") and not ner["kpi"]:
            # Only inherit geography when: no new geo AND no new KPI
            # (user is continuing same topic with same context)
            prior_geo = entity_hist["geography"]
            state["geography"] = prior_geo
            state["_geo_list"] = [prior_geo]
            geo_list = [prior_geo]
            print(f"[NER] Inheriting geography from history: {prior_geo}")
        # else: leave geography/geo_list as None/[] → Node 2 will ask

        for field in ["hospital", "department", "time_period"]:
            value = ner.get(field)
            if value:
                state[field] = value
                entity_hist[field] = value
            elif has_prior_turns and entity_hist.get(field) and not state.get(field):
                state[field] = entity_hist[field]

        state["entity_history"] = entity_hist

        # Persist normalized month into resolved_filters
        if ner.get("time_period"):
            state.setdefault("resolved_filters", {})
            state["resolved_filters"]["month"] = ner["time_period"]

        print(f"\nExtracted KPIs    : {ner['kpi']}")
        print(f"Extracted Geo list: {geo_list}")
        print(f"Other entities    : hospital={ner.get('hospital')}, dept={ner.get('department')}, time={ner.get('time_period')}")

    except Exception as e:
        import traceback
        print("NER Parse Error:", e)
        traceback.print_exc()

    history.append({"role": "user", "content": query})
    state["conversation_history"] = history

    return state


# =====================================================
# NODE 2 — FILTER RESOLUTION (Geography)
# Inline classification: this node itself asks for clarification
# when geography is missing or ambiguous. No external classifier.
# =====================================================

def filter_resolution_node(state: HospitalState) -> HospitalState:

    print("\n" + "=" * 80)
    print("NODE 2 : FILTER RESOLUTION")
    print("=" * 80)

    def _norm_geo(s: str) -> str:
        return s.lower().replace("-", "").replace(" ", "").strip()

    def _load_all_options() -> Dict[str, List[str]]:
        """
        Load all valid geography options directly from PostgreSQL — the single
        source of truth. Returns a dict with keys 'zones', 'hospitals', 'states'.
        Milvus is NOT used for building the options list to avoid stale/wrong data.
        """
        engine = create_engine(DATABASE_URL)
        df = pd.read_sql(
            "SELECT DISTINCT zone, hospital_name, state FROM hospitals ORDER BY zone, hospital_name;",
            engine,
        )
        zones     = sorted(df["zone"].dropna().unique().tolist())
        hospitals = sorted(df["hospital_name"].dropna().unique().tolist())
        states    = sorted(df["state"].dropna().unique().tolist())
        return {"zones": zones, "hospitals": hospitals, "states": states}

    def _resolve_one_geography(geography: str) -> Optional[Dict[str, str]]:
        """
        Resolve a geography string to a {field: value} filter dict.
        Priority:
          1. Exact hospital name match in PostgreSQL
          2. Exact zone match in PostgreSQL
          3. Exact state match in PostgreSQL
          4. Milvus semantic fallback (with a higher confidence threshold)
        This guarantees "Apollo Madurai" → hospital=Apollo Madurai (South-B),
        NOT a random zone from embedding similarity.
        """
        geo_stripped = geography.strip()
        geo_norm     = _norm_geo(geo_stripped)

        engine = create_engine(DATABASE_URL)
        df = pd.read_sql(
            "SELECT DISTINCT zone, hospital_name, state FROM hospitals;",
            engine,
        )

        # 1. Exact hospital name match (case-insensitive)
        for _, row in df.iterrows():
            if _norm_geo(str(row["hospital_name"])) == geo_norm:
                print(f"[GEO-RESOLVE] Exact hospital match: {row['hospital_name']}")
                return {"hospital": row["hospital_name"]}

        # 2. Exact zone match
        for _, row in df.iterrows():
            if _norm_geo(str(row["zone"])) == geo_norm:
                print(f"[GEO-RESOLVE] Exact zone match: {row['zone']}")
                return {"zone": row["zone"]}

        # 3. Exact state match
        for _, row in df.iterrows():
            if _norm_geo(str(row["state"])) == geo_norm:
                print(f"[GEO-RESOLVE] Exact state match: {row['state']}")
                return {"state": row["state"]}

        # 4. Partial hospital name match (e.g. "Apollo Chennai" ≈ "apollochennai")
        for _, row in df.iterrows():
            hosp_norm = _norm_geo(str(row["hospital_name"]))
            if geo_norm in hosp_norm or hosp_norm in geo_norm:
                print(f"[GEO-RESOLVE] Partial hospital match: {row['hospital_name']}")
                return {"hospital": row["hospital_name"]}

        # 5. Partial zone match (e.g. "south-a" → "South-A")
        for _, row in df.iterrows():
            zone_norm = _norm_geo(str(row["zone"]))
            if geo_norm in zone_norm or zone_norm in geo_norm:
                print(f"[GEO-RESOLVE] Partial zone match: {row['zone']}")
                return {"zone": row["zone"]}

        # 6. Milvus semantic fallback — only accept high-confidence hits (≥ 0.80)
        print(f"[GEO-RESOLVE] No DB match for '{geography}', trying Milvus…")
        hits = search_enum(geography, top_k=5)
        if hits and hits[0].score >= 0.80:
            text = hits[0].entity.get("text", "")
            if "=" in text:
                f, v = text.split("=", 1)
                f, v = f.strip().lower(), v.strip()
                if f in ("zone", "state", "hospital"):
                    print(f"[GEO-RESOLVE] Milvus match: {f}={v}  score={hits[0].score:.4f}")
                    return {f: v}

        print(f"[GEO-RESOLVE] Could not resolve '{geography}'")
        return None

    # ── Get the full geography list from Node 1 ────────────────────────────
    geo_list  = state.get("_geo_list", [])
    geography = state.get("geography")  # primary geography (first in list)

    # ── Geography missing → ask user with STRUCTURED options ───────────────
    if not geography and not geo_list:
        print("\nGeography not provided — asking user for structured clarification.")

        opts = _load_all_options()

        # Build structured option list with clear section separators.
        # "--- Zones ---" etc. are non-selectable headers shown in the UI.
        zone_options     = [f"Zone: {z}"     for z in opts["zones"]]
        hospital_options = [f"Hospital: {h}" for h in opts["hospitals"]]
        state_options    = [f"State: {s}"    for s in opts["states"]]

        structured_options = (
            ["--- Zones ---"]     + zone_options +
            ["--- Hospitals ---"] + hospital_options +
            ["--- States ---"]    + state_options
        )

        # Store raw lists so resume can reconstruct the full structured list
        state["_geo_options_zones"]     = opts["zones"]
        state["_geo_options_hospitals"] = opts["hospitals"]
        state["_geo_options_states"]    = opts["states"]

        raise ClarificationRequiredException(
            prompt="Please select a zone, hospital, or state to analyse:",
            options=structured_options,
            state=state,
            node="filter_resolution_node",
            allow_custom_input=True,
        )

    # ── Use geo_list if populated, otherwise fall back to single geography ──
    if not geo_list and geography:
        geo_list = [geography]

    # ── Ambiguous bare direction check (South/North/East/West without suffix) ─
    _BARE_DIRECTIONS = {"south", "north", "east", "west"}
    if len(geo_list) == 1:
        user_norm = _norm_geo(geo_list[0])
        if user_norm in _BARE_DIRECTIONS:
            # Load matching zones from DB directly
            engine = create_engine(DATABASE_URL)
            df = pd.read_sql(
                f"SELECT DISTINCT zone FROM hospitals WHERE LOWER(zone) LIKE '{geo_list[0].lower()}%' ORDER BY zone;",
                engine,
            )
            matching_zones = df["zone"].tolist()

            if len(matching_zones) > 1:
                print(f"[FILTER] Ambiguous direction '{geo_list[0]}' — {matching_zones}")
                raise ClarificationRequiredException(
                    prompt=f"Multiple {geo_list[0].capitalize()} zones found. Which one did you mean?",
                    options=[f"Zone: {z}" for z in matching_zones],
                    state=state,
                    node="filter_resolution_node",
                    allow_custom_input=False,
                )
            elif len(matching_zones) == 1:
                geo_list = [matching_zones[0]]

    # ── Resolve ALL geographies from DB ────────────────────────────────────
    resolved_geo_list = []
    for geo in geo_list:
        resolved = _resolve_one_geography(geo)
        if resolved:
            resolved_geo_list.append(resolved)
            print(f"  → Resolved '{geo}' → {resolved}")

    if not resolved_geo_list:
        opts = _load_all_options()
        zone_options     = [f"Zone: {z}"     for z in opts["zones"]]
        hospital_options = [f"Hospital: {h}" for h in opts["hospitals"]]
        state_options    = [f"State: {s}"    for s in opts["states"]]
        structured_options = (
            ["--- Zones ---"]     + zone_options +
            ["--- Hospitals ---"] + hospital_options +
            ["--- States ---"]    + state_options
        )
        state["_geo_options_zones"]     = opts["zones"]
        state["_geo_options_hospitals"] = opts["hospitals"]
        state["_geo_options_states"]    = opts["states"]
        raise ClarificationRequiredException(
            prompt=f"Could not identify '{', '.join(geo_list)}'. Please select a valid zone, hospital, or state:",
            options=structured_options,
            state=state,
            node="filter_resolution_node",
            allow_custom_input=True,
        )

    # ── Store resolved geographies ─────────────────────────────────────────
    state.setdefault("resolved_filters", {})
    state["resolved_filters"].update(resolved_geo_list[0])  # primary for compat
    state["_resolved_geo_list"] = resolved_geo_list

    state.setdefault("entity_history", {})
    state["entity_history"]["geography"] = geo_list[0] if geo_list else geography
    state["entity_history"]["resolved_geography"] = list(resolved_geo_list[0].values())[0]

    print("\nResolved Geo List:", resolved_geo_list)
    print("Resolved Filters (primary):", state["resolved_filters"])
    return state


# =====================================================
# NODE 3 — GRANULARITY / KPI RESOLUTION
# Inline classification: this node itself handles missing/ambiguous KPI.
# Multi-KPI: resolves all KPIs in the list and stores list of granularity dicts.
# =====================================================

def granularity_resolution_node(state: HospitalState) -> HospitalState:

    print("\n" + "=" * 80)
    print("NODE 3 : GRANULARITY RESOLUTION")
    print("=" * 80)

    print("\nDEBUG NODE 3")
    print("resolved_filters =", state.get("resolved_filters"))
    print("entity_history =", state.get("entity_history"))
    print("kpi =", state.get("kpi"))

    kpi_list = state.get("kpi")

    # Normalise to a list
    if not kpi_list:
        kpi_list = []
    elif isinstance(kpi_list, str):
        kpi_list = [kpi_list]

    # ── KPI missing — inline clarification ─────────────────────────────────
    if not kpi_list:
        print("\nKPI not provided. Checking entity history first…")
        prior_kpi = state.get("entity_history", {}).get("kpi")
        if prior_kpi:
            kpi_list = prior_kpi if isinstance(prior_kpi, list) else [prior_kpi]
            print(f"KPI inherited from entity_history: {kpi_list}")
            state["kpi"] = kpi_list
        else:
            # Build KPI options list
            sample_hits = search_column("metric", top_k=50)
            allowed_kpis = {"admissions", "discharges", "revenue", "occupancy_rate"}
            available_options = []

            for h in sample_hits:
                text = h.entity.get("text", "")
                try:
                    parts = text.split()
                    if len(parts) < 2:
                        continue
                    column_name = parts[1].split("=")[1]
                    if column_name.lower() not in allowed_kpis:
                        continue
                    available_options.append(column_name)
                except Exception:
                    continue

            available_options = sorted(set(available_options)) or [
                "admissions", "discharges", "revenue", "occupancy_rate"
            ]

            # This node raises its own clarification — no external classifier
            raise ClarificationRequiredException(
                prompt="Which KPI or metric would you like to analyse? (You can also type a custom metric)",
                options=available_options,
                state=state,
                node="granularity_resolution_node",
                allow_custom_input=True,
            )

    # ── KPI catalog: DB-backed lookup, no Milvus for known KPIs ──────────────
    KPI_CATALOG = {
        "admissions":     {"table": "hospital_metrics", "column": "admissions"},
        "discharges":     {"table": "hospital_metrics", "column": "discharges"},
        "revenue":        {"table": "hospital_metrics", "column": "revenue"},
        "occupancy_rate": {"table": "hospital_metrics", "column": "occupancy_rate"},
        "occupancyrate":  {"table": "hospital_metrics", "column": "occupancy_rate"},
        "occupancy":      {"table": "hospital_metrics", "column": "occupancy_rate"},
        "patients":       {"table": "patient_visits",   "column": "patient_id"},
        "patient_count":  {"table": "patient_visits",   "column": "patient_id"},
        "doctors":        {"table": "doctors",          "column": "doctor_id"},
        "doctor_count":   {"table": "doctors",          "column": "doctor_id"},
    }

    NUMERIC_COLS = {"revenue", "admissions", "discharges", "occupancy_rate", "bill_amount"}

    def _norm_kpi(s: str) -> str:
        return s.lower().replace("-", "").replace("_", "").replace(" ", "").strip()

    def _resolve_single_kpi(kpi: str) -> Optional[Dict]:
        """Resolve a single KPI string to {kpi, table, column} dict.
        Uses the catalog first; Milvus only for unknown custom KPIs.
        """
        kpi_norm = _norm_kpi(kpi)
        catalog_hit = KPI_CATALOG.get(kpi_norm)

        if catalog_hit:
            print(f"[KPI-CATALOG] Direct match for '{kpi}' → {catalog_hit['table']}.{catalog_hit['column']}")
            return {"kpi": kpi, "table": catalog_hit["table"], "column": catalog_hit["column"]}

        # Milvus fallback for custom/unknown KPIs
        hits = search_column(kpi, top_k=5)
        if not hits:
            return None

        hit = hits[0]
        for h in hits:
            raw_text = (h.entity or {}).get("text", "")
            for part in raw_text.split():
                if part.startswith("kpi=") or part.startswith("column="):
                    candidate_val = part.split("=", 1)[1]
                    if _norm_kpi(candidate_val) == kpi_norm:
                        hit = h
                        break

        print(f"[KPI-MILVUS] Auto-resolved '{kpi}': {hit.entity.get('text')}  score={hit.score:.4f}")

        matched_text = hit.entity.get("text")
        parts = matched_text.split()
        table_name  = parts[0].split("=")[1]
        column_name = parts[1].split("=")[1]

        # Guard: reject non-numeric columns silently
        if column_name.lower() not in NUMERIC_COLS:
            print(f"[KPI-MILVUS] Rejected non-numeric column '{column_name}' for KPI '{kpi}'")
            return None

        return {"kpi": kpi, "table": table_name, "column": column_name}

    resolved_granularities = []
    for kpi in kpi_list:
        g = _resolve_single_kpi(kpi)
        if g:
            resolved_granularities.append(g)
            print(f"Resolved KPI '{kpi}': table={g['table']}, column={g['column']}")

    if not resolved_granularities:
        raise ValueError("Could not resolve any KPI from the query.")

    # Store as list; downstream nodes handle both single and multi
    state["granularity"] = resolved_granularities

    state.setdefault("entity_history", {})
    state["entity_history"]["kpi"] = kpi_list
    state["entity_history"]["kpi_table"]  = resolved_granularities[0]["table"]
    state["entity_history"]["kpi_column"] = resolved_granularities[0]["column"]

    print("Resolved Granularities:", resolved_granularities)
    return state


# =====================================================
# NODE 4 — TABLE SELECTION  (LLM-driven, multi-KPI aware)
# =====================================================

def table_selection_node(state: HospitalState) -> HospitalState:

    print("\n" + "=" * 80)
    print("NODE 4 : TABLE SELECTION")
    print("=" * 80)

    schema_metadata = get_schema_metadata()

    selected_tables = SUPERVISOR.select_tables(
        granularity      = state.get("granularity", {}),
        resolved_filters = state.get("resolved_filters", {}),
        schema_metadata  = schema_metadata,
        user_query       = state["user_query"],
    )

    # Ensure all KPI tables are included
    granularity = state.get("granularity", [])
    if isinstance(granularity, dict):
        granularity = [granularity]

    for g in granularity:
        table_name = g.get("table")
        if table_name and table_name not in selected_tables:
            selected_tables.append(table_name)

    if any(k in state.get("resolved_filters", {}) for k in ["zone", "hospital", "state", "city"]):
        if "hospitals" not in selected_tables:
            selected_tables.append("hospitals")

    state["selected_tables"] = selected_tables
    print("Selected Tables:", selected_tables)
    return state


# =====================================================
# NODE 5 — RBAC  (code-based: security enforcement)
# =====================================================

def rbac_node(state: HospitalState) -> HospitalState:

    global CURRENT_USER

    print("\n" + "=" * 80)
    print("NODE 5 : RBAC")
    print("=" * 80)

    engine = create_engine(DATABASE_URL)

    user_df = pd.read_sql(
        f"SELECT * FROM users WHERE username = '{CURRENT_USER}'",
        engine,
    )

    if user_df.empty:
        raise ValueError(f"User not found: {CURRENT_USER}")

    user = user_df.iloc[0]
    role       = user["role"]
    zone       = user["zone"]
    hospital   = user["hospital"]
    user_state = str(user["state"]).strip()

    state["current_user"] = CURRENT_USER
    state["user_role"]    = role

    resolved_filters   = state.get("resolved_filters", {})
    requested_zone     = resolved_filters.get("zone")
    requested_state    = resolved_filters.get("state")
    requested_hospital = resolved_filters.get("hospital")

    if role == "Admin":
        state["rbac_filters"] = {}

    elif role == "Regional_Manager":
        state["rbac_filters"] = {"zone": zone}
        if requested_zone and requested_zone != zone:
            raise PermissionError(
                f"Access Denied. You do not have permission to access '{requested_zone}' region data.\n"
                f"Your access is restricted to Region: {zone}"
            )

    elif role in ["Hospital_Manager", "Doctor", "Analyst"]:
        state["rbac_filters"] = {"hospital": hospital, "zone": zone}

        if requested_hospital and requested_hospital != hospital:
            raise PermissionError(
                f"Access Denied. You do not have permission to access data for '{requested_hospital}'.\n"
                f"Your access is restricted to Hospital: {hospital}, Region: {zone}"
            )
        if requested_zone and requested_zone != zone:
            raise PermissionError(
                f"Access Denied. You do not have permission to access '{requested_zone}' region data.\n"
                f"Your access is restricted to Hospital: {hospital}, Region: {zone}"
            )
        if requested_state and requested_state.strip().lower() != user_state.lower():
            raise PermissionError(
                f"Access Denied. You do not have permission to access '{requested_state}' state data.\n"
                f"Your access is restricted to Hospital: {hospital}, State: {user_state}, Region: {zone}"
            )
    else:
        raise ValueError(f"Unsupported Role: {role}")

    print(f"Current User : {CURRENT_USER}")
    print(f"Role         : {role}")
    print("RBAC Filters :", state["rbac_filters"])
    return state


# =====================================================
# NODE 6 — SQL GENERATION  (multi-KPI: generates one SQL per KPI)
# =====================================================

def sql_generation_node(state: HospitalState) -> HospitalState:

    print("\n" + "=" * 80)
    print("NODE 6 : SQL GENERATION")
    print("=" * 80)

    granularity = state.get("granularity")
    if not granularity:
        raise ValueError("No KPI resolved — cannot generate SQL.")

    if isinstance(granularity, dict):
        granularity = [granularity]

    # Multi-geography expansion: one SQL per geography per KPI
    resolved_geo_list = state.get("_resolved_geo_list")
    if not resolved_geo_list:
        # Single geography — wrap in list
        resolved_geo_list = [state.get("resolved_filters", {})]

    print("\nDEBUG SQL INPUT")
    print("Resolved Geo List:", resolved_geo_list)
    print("RBAC Filters:",      state.get("rbac_filters", {}))
    print("Selected Tables:",   state.get("selected_tables", []))
    print("Granularity:",       granularity)

    # Build (geo, kpi) pairs — cartesian product
    sql_parts       = []
    granularity_out = []   # parallel list tracking which (geo, kpi) each sql belongs to

    for geo_filters in resolved_geo_list:
        for g in granularity:
            # Build a per-query resolved_filters combining geo + month
            per_query_filters = {}
            # Carry over month from resolved_filters if present
            if state.get("resolved_filters", {}).get("month"):
                per_query_filters["month"] = state["resolved_filters"]["month"]
            # Add this geography's filters
            per_query_filters.update(geo_filters)

            # Tag the granularity entry with the specific geo for canonical rewrite
            g_tagged = dict(g)
            g_tagged["_geo_filters"] = geo_filters   # used by validator

            sql_parts.append(None)          # placeholder — validator will fill
            granularity_out.append(g_tagged)

            print(f"\n[SQL-GEN] KPI='{g.get('kpi')}' geo={geo_filters} → will be canonically built in validator")

    state["_sql_parts"]      = sql_parts       # all None — validator builds them
    state["_granularity_list"] = granularity_out
    state["sql_query"]       = "(pending canonical rewrite in Node 7)"
    return state


# =====================================================
# NODE 7 — SQL VALIDATION (handles multi-KPI)
# =====================================================

def sql_validation_node(state: HospitalState) -> HospitalState:

    print("\n" + "=" * 80)
    print("NODE 7 : SQL VALIDATION")
    print("=" * 80)

    sql_parts    = state.get("_sql_parts") or [state.get("sql_query", "")]
    granularity_list = state.get("_granularity_list") or []
    if isinstance(state.get("granularity"), dict):
        granularity_list = [state["granularity"]]

    resolved       = state.get("resolved_filters", {})
    rbac           = state.get("rbac_filters", {})
    schema         = get_schema_structure()

    # Aggregation map used by canonical rewrite
    AGG_MAP = {
        "revenue":        "SUM",
        "admissions":     "SUM",
        "discharges":     "SUM",
        "occupancy_rate": "AVG",
    }

    def _build_canonical_sql(granularity: Dict) -> str:
        """
        Always build a guaranteed-correct, properly-aggregated SQL for one KPI.
        Uses the _geo_filters embedded in the granularity dict (set by Node 6)
        so each (geography, KPI) pair gets the right WHERE clause.
        Falls back to state-level resolved/rbac filters when _geo_filters absent.
        """
        kpi_table = granularity.get("table",  "hospital_metrics")
        kpi_col   = granularity.get("column", "revenue")

        # Validate column is numeric/aggregatable — never SUM a text column
        NUMERIC_COLS = {"revenue", "admissions", "discharges", "occupancy_rate",
                        "bill_amount", "patient_id"}
        if kpi_col.lower() not in NUMERIC_COLS:
            raise ValueError(
                f"Column '{kpi_col}' in table '{kpi_table}' is not a numeric KPI "
                f"and cannot be aggregated. Valid KPIs: {sorted(NUMERIC_COLS)}"
            )

        agg         = AGG_MAP.get(kpi_col.lower(), "SUM")
        select_expr = f"{agg}(hm.{kpi_col}) AS {kpi_col}_total"

        # Per-query geo filters take priority; fall back to state-level resolved
        per_query_geo = granularity.get("_geo_filters", {})
        effective     = dict(resolved)          # start with state-level filters
        effective.update(per_query_geo)         # override with per-query geo

        geo_filters  = {k: v for k, v in effective.items() if k in ("zone", "state", "city")}
        hosp_filter  = effective.get("hospital") or rbac.get("hospital", "")
        month_filter = effective.get("month")

        needs_hospitals_join = bool(geo_filters) or bool(hosp_filter)

        where_parts = []

        if month_filter:
            where_parts.append(f"hm.month = '{month_filter}'")

        if needs_hospitals_join:
            for f2, v in geo_filters.items():
                where_parts.append(f"h.{f2} = '{v}'")
            if hosp_filter and hosp_filter.upper() != "ALL":
                where_parts.append(f"h.hospital_name = '{hosp_filter}'")

        # RBAC zone filter
        rbac_zone = rbac.get("zone", "")
        if rbac_zone and rbac_zone.upper() != "ALL" and not effective.get("zone"):
            if needs_hospitals_join:
                where_parts.append(f"h.zone = '{rbac_zone}'")

        where_clause = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

        if needs_hospitals_join:
            sql = (
                f"SELECT {select_expr} "
                f"FROM {kpi_table} hm "
                f"JOIN hospitals h ON hm.hospital = h.hospital_name "
                f"{where_clause}"
            ).strip()
        else:
            sql = (
                f"SELECT {select_expr} "
                f"FROM {kpi_table} hm "
                f"{where_clause}"
            ).strip()

        return sql

    def _validate_single(sql: Optional[str], granularity: Dict) -> str:
        """
        Build canonical, properly-aggregated SQL for one (KPI, geography) pair.
        If a non-None LLM sql was provided, safety-check it before discarding.
        """
        if sql:
            # Safety check on LLM output before discarding it
            forbidden = ["DROP", "DELETE", "TRUNCATE", "INSERT", "UPDATE", "ALTER", "EXEC"]
            upper_sql = sql.upper()
            for keyword in forbidden:
                if re.search(r'\b' + keyword + r'\b', upper_sql):
                    raise ValueError(f"Unsafe SQL keyword detected: {keyword}")

        # Always use the canonical rewrite — guarantees correct aggregation
        canonical = _build_canonical_sql(granularity)
        print(f"[VALIDATOR] Canonical SQL for KPI '{granularity.get('kpi', '')}' geo={granularity.get('_geo_filters', {})}:\n{canonical}")
        return canonical

    validated_parts = []
    for i, (sql, g) in enumerate(zip(sql_parts, granularity_list)):
        validated = _validate_single(sql, g)
        validated_parts.append(validated)

    state["_validated_sql_parts"] = validated_parts
    state["validated_sql"]        = " ;; ".join(validated_parts)
    state["sql_query"]            = state["validated_sql"]

    print("SQL Validation Passed.")
    return state


# =====================================================
# NODE 8 — EXECUTE QUERY (multi-KPI: runs all SQLs, merges results)
# =====================================================

def execute_query_node(state: HospitalState) -> HospitalState:

    print("\n" + "=" * 80)
    print("NODE 8 : EXECUTE QUERY")
    print("=" * 80)

    engine = create_engine(DATABASE_URL)

    validated_parts = state.get("_validated_sql_parts")
    if not validated_parts:
        raw = state.get("validated_sql") or state.get("sql_query", "")
        validated_parts = [p.strip() for p in raw.split(";;") if p.strip()]

    granularity_list = state.get("_granularity_list") or []

    all_results = []
    all_sqls    = []

    for i, sql in enumerate(validated_parts):
        sql = _extract_sql_from_response(sql)
        all_sqls.append(sql)
        g_entry   = granularity_list[i] if i < len(granularity_list) else {}
        kpi_label = g_entry.get("kpi", f"KPI_{i+1}")
        geo_label = list(g_entry.get("_geo_filters", {}).values())
        geo_label = geo_label[0] if geo_label else ""
        row_label = f"{kpi_label}" + (f" ({geo_label})" if geo_label else "")

        print(f"\nExecuting SQL for '{row_label}':\n{sql}")
        try:
            result_df = pd.read_sql(sql, engine)
            result_df["_kpi"] = row_label
            all_results.extend(result_df.to_dict(orient="records"))
            print(result_df)
        except Exception as e:
            print(f"Execution Error for '{row_label}':", e)
            all_results.append({"_kpi": row_label, "error": str(e)})

    # Update sql_query with clean joined SQL
    state["sql_query"]    = " ;\n\n".join(all_sqls)
    state["validated_sql"] = state["sql_query"]
    state["result"]       = all_results

    return state


# =====================================================
# NODE 9 — RESPONSE FORMATTER (multi-KPI aware)
# =====================================================

def response_formatter_node(state: HospitalState) -> HospitalState:

    print("\n" + "=" * 80)
    print("NODE 9 : RESPONSE FORMATTER")
    print("=" * 80)

    result = state.get("result")

    if not result:
        state["final_response"] = "No data found for your query."
        print(state["final_response"])
        return state

    if isinstance(result, list) and len(result) == 1 and "error" in result[0]:
        error_msg = result[0]["error"]
        state["final_response"] = f"The query could not be executed. Database error: {error_msg}"
        print(state["final_response"])
        state.setdefault("conversation_history", []).append({
            "role": "assistant",
            "content": state["final_response"],
        })
        return state

    MAX_ROWS = 20
    result_for_llm = result[:MAX_ROWS] if isinstance(result, list) else result

    print("\nNODE 9 DEBUG — Result Rows:", len(result) if isinstance(result, list) else 1)

    response_text = SUPERVISOR.format_response(
        user_query = state["user_query"],
        result     = result_for_llm,
        state      = state,
    )

    state["final_response"] = response_text

    history = state.get("conversation_history", [])
    history.append({"role": "assistant", "content": response_text})
    state["conversation_history"] = history

    print("\nFormatted Response:\n", response_text)
    return state


# =====================================================
# CLARIFICATION RESUMPTION HELPERS
# Each node resumes itself — no external classifier dispatching.
# =====================================================

def _resolve_user_answer_to_geography(answer: str, saved_options: List[str]) -> str:
    """Convert user answer (1-based index OR typed value) to a geography string."""
    answer = answer.strip()
    try:
        idx = int(answer) - 1
        if 0 <= idx < len(saved_options):
            return saved_options[idx]
    except ValueError:
        pass
    # User typed a custom value
    return answer


def _resolve_user_answer_to_kpi(answer: str, saved_options: List[str]) -> str:
    """Convert user answer (1-based index OR typed KPI name) to a KPI string."""
    answer = answer.strip()
    try:
        idx = int(answer) - 1
        if 0 <= idx < len(saved_options):
            return saved_options[idx]
    except ValueError:
        pass
    return answer


def _resume_filter_resolution(state: HospitalState, answer: str) -> HospitalState:
    """
    Node 2 inline resume.
    Handles: 1-based index, "Zone: South-A", "Hospital: Apollo Chennai",
             "State: Tamil Nadu", raw typed value, multi-value input (takes first).
    Section-header rows ("--- Zones ---") are skipped when resolving by index.
    """
    zone_options     = state.pop("_geo_options_zones",     [])
    hospital_options = state.pop("_geo_options_hospitals", [])
    state_options    = state.pop("_geo_options_states",    [])
    state.pop("_clarification_options", None)
    state.pop("_clarification_hits",    None)

    # Rebuild selectable list (no header rows) for index-based fallback
    selectable = (
        [f"Zone: {z}"     for z in zone_options]     +
        [f"Hospital: {h}" for h in hospital_options] +
        [f"State: {s}"    for s in state_options]
    )

    raw_answer = answer.strip()

    # ── 1. Try 1-based index into selectable items only ────────────────────
    geography_raw = None
    try:
        idx = int(raw_answer) - 1
        if 0 <= idx < len(selectable):
            geography_raw = selectable[idx]
    except ValueError:
        pass

    # ── 2. Typed text: take first segment before " and " / "," / "&" ───────
    if geography_raw is None:
        parts        = re.split(r"\s+and\s+|,|&", raw_answer, flags=re.IGNORECASE)
        geography_raw = parts[0].strip()

    # ── 3. Strip "Zone: " / "Hospital: " / "State: " prefixes ─────────────
    def _strip_prefix(s: str) -> str:
        for prefix in ("Zone: ", "Hospital: ", "State: "):
            if s.startswith(prefix):
                return s[len(prefix):]
        return s

    geography = _strip_prefix(geography_raw)
    print(f"\nUser selected geography: '{geography_raw}' → resolved as: '{geography}'")

    # ── 4. Resolve to {field: value} using DB-first lookup ─────────────────
    def _norm_geo(s: str) -> str:
        return s.lower().replace("-", "").replace(" ", "").strip()

    engine = create_engine(DATABASE_URL)
    df     = pd.read_sql(
        "SELECT DISTINCT zone, hospital_name, state FROM hospitals;",
        engine,
    )
    geo_norm = _norm_geo(geography)

    resolved_filter = None

    for _, row in df.iterrows():
        if _norm_geo(str(row["hospital_name"])) == geo_norm:
            resolved_filter = {"hospital": row["hospital_name"]}
            print(f"[RESUME] Exact hospital match: {row['hospital_name']}")
            break

    if resolved_filter is None:
        for _, row in df.iterrows():
            if _norm_geo(str(row["zone"])) == geo_norm:
                resolved_filter = {"zone": row["zone"]}
                print(f"[RESUME] Exact zone match: {row['zone']}")
                break

    if resolved_filter is None:
        for _, row in df.iterrows():
            if _norm_geo(str(row["state"])) == geo_norm:
                resolved_filter = {"state": row["state"]}
                print(f"[RESUME] Exact state match: {row['state']}")
                break

    if resolved_filter is None:
        for _, row in df.iterrows():
            if geo_norm in _norm_geo(str(row["hospital_name"])):
                resolved_filter = {"hospital": row["hospital_name"]}
                print(f"[RESUME] Partial hospital match: {row['hospital_name']}")
                break

    if resolved_filter is None:
        for _, row in df.iterrows():
            if geo_norm in _norm_geo(str(row["zone"])):
                resolved_filter = {"zone": row["zone"]}
                print(f"[RESUME] Partial zone match: {row['zone']}")
                break

    if resolved_filter is None:
        hits = search_enum(geography, top_k=3)
        if hits and hits[0].score >= 0.80:
            text = hits[0].entity.get("text", "")
            if "=" in text:
                f, v = text.split("=", 1)
                resolved_filter = {f.strip().lower(): v.strip()}
                print(f"[RESUME] Milvus fallback: {resolved_filter}")

    if resolved_filter is None:
        raise ValueError(
            f"Could not resolve geography '{geography}' to any known zone, hospital, or state."
        )

    field = list(resolved_filter.keys())[0]
    value = list(resolved_filter.values())[0]

    state["geography"] = geography
    state.setdefault("resolved_filters", {})
    state["resolved_filters"][field] = value
    state["_geo_list"]          = [geography]
    state["_resolved_geo_list"] = [resolved_filter]

    state.setdefault("entity_history", {})
    state["entity_history"]["geography"]          = geography
    state["entity_history"]["resolved_geography"] = value

    print(f"Resolved geography filter: {field} = {value}")
    return state


def _resume_granularity_resolution(state: HospitalState, answer: str) -> HospitalState:
    """
    Node 3 inline resume: user provided a KPI answer.
    Accepts 1-based index OR custom typed KPI name.
    Uses the KPI catalog directly — no Milvus — to avoid wrong table resolution.
    """
    saved_options = state.pop("_clarification_options", [])
    state.pop("_clarification_hits", None)

    kpi = _resolve_user_answer_to_kpi(answer, saved_options)
    print(f"\nUser selected/typed KPI: {kpi}")

    # ── Resolve KPI against the known catalog (DB-backed, not Milvus) ───────
    KPI_CATALOG = {
        "admissions":     {"table": "hospital_metrics", "column": "admissions"},
        "discharges":     {"table": "hospital_metrics", "column": "discharges"},
        "revenue":        {"table": "hospital_metrics", "column": "revenue"},
        "occupancy_rate": {"table": "hospital_metrics", "column": "occupancy_rate"},
        "occupancyrate":  {"table": "hospital_metrics", "column": "occupancy_rate"},
        "occupancy":      {"table": "hospital_metrics", "column": "occupancy_rate"},
        "patients":       {"table": "patient_visits",   "column": "patient_id"},
        "patient_count":  {"table": "patient_visits",   "column": "patient_id"},
        "doctors":        {"table": "doctors",          "column": "doctor_id"},
        "doctor_count":   {"table": "doctors",          "column": "doctor_id"},
    }

    def _norm_kpi(s: str) -> str:
        return s.lower().replace("-", "").replace("_", "").replace(" ", "").strip()

    kpi_norm = _norm_kpi(kpi)
    catalog_hit = KPI_CATALOG.get(kpi_norm)

    if catalog_hit:
        table_name  = catalog_hit["table"]
        column_name = catalog_hit["column"]
        print(f"[KPI-CATALOG] Direct match for '{kpi}' → {table_name}.{column_name}")
    else:
        # Milvus fallback — only for unknown custom KPIs
        hits = search_column(kpi, top_k=5)
        if not hits:
            raise ValueError(f"Could not resolve KPI '{kpi}'")

        hit = hits[0]
        for h in hits:
            raw_text = (h.entity or {}).get("text", "")
            for part in raw_text.split():
                if part.startswith("kpi=") or part.startswith("column="):
                    candidate_val = part.split("=", 1)[1]
                    if _norm_kpi(candidate_val) == kpi_norm:
                        hit = h
                        break

        print(f"[KPI-MILVUS] Resolved '{kpi}': {hit.entity.get('text')}  score={hit.score:.4f}")
        matched_text = hit.entity.get("text")
        parts_kpi    = matched_text.split()
        table_name   = parts_kpi[0].split("=")[1]
        column_name  = parts_kpi[1].split("=")[1]

    # Validate the column is actually numeric
    NUMERIC_COLS = {"revenue", "admissions", "discharges", "occupancy_rate", "bill_amount"}
    if column_name.lower() not in NUMERIC_COLS:
        raise ValueError(
            f"'{kpi}' resolves to column '{column_name}' on table '{table_name}' "
            f"which is not a numeric KPI. Valid options: admissions, discharges, revenue, occupancy_rate"
        )

    state["kpi"] = [kpi]
    state["granularity"] = [{"kpi": kpi, "table": table_name, "column": column_name}]

    state.setdefault("entity_history", {})
    state["entity_history"]["kpi"]        = [kpi]
    state["entity_history"]["kpi_table"]  = table_name
    state["entity_history"]["kpi_column"] = column_name

    print(f"Resolved KPI: table={table_name}, column={column_name}")
    return state


def resume_from_clarification(
    state: HospitalState,
    answer: str,
    node: str,
) -> HospitalState:
    """Dispatch clarification answer to the correct node's inline handler."""
    if node == "filter_resolution_node":
        return _resume_filter_resolution(state, answer)
    elif node == "granularity_resolution_node":
        return _resume_granularity_resolution(state, answer)
    else:
        raise ValueError(f"Unknown clarification node: {node}")


# =====================================================
# PIPELINE RUNNER
# Session is maintained: entity_history and conversation_history
# carry forward across all turns for the same user.
# =====================================================

def run_hospital_agent(
    query: str,
    conversation_history: List[Dict] = None,
    entity_history: Dict             = None,
    resume_state: Optional[HospitalState] = None,
    clarification_answer: Optional[str] = None,
    clarification_node: Optional[str] = None,
) -> Dict:
    """
    Run the full Hospital Agent pipeline.

    Supports:
    - Multi-KPI queries  (e.g. "show revenue and admissions")
    - Inline clarification with custom input  (user types or picks an option)
    - Session continuity across turns  (entity_history + conversation_history)
    """

    # ── Resume from clarification ──────────────────────────────────────────
    if resume_state and clarification_answer and clarification_node:
        state = resume_state

        # Merge incoming conversation context if richer than what's saved
        if conversation_history:
            existing = {
                json.dumps(m, sort_keys=True)
                for m in state.get("conversation_history", [])
            }
            for msg in conversation_history:
                if json.dumps(msg, sort_keys=True) not in existing:
                    state.setdefault("conversation_history", []).append(msg)

        # Apply the clarification answer (node handles its own resolution)
        state = resume_from_clarification(
            state=state,
            answer=clarification_answer,
            node=clarification_node,
        )

        # Continue pipeline from the node AFTER clarification
        if clarification_node == "filter_resolution_node":
            state = granularity_resolution_node(state)
            state = table_selection_node(state)
            state = rbac_node(state)
            state = sql_generation_node(state)
            state = sql_validation_node(state)
            state = execute_query_node(state)
            state = response_formatter_node(state)

        elif clarification_node == "granularity_resolution_node":
            state = table_selection_node(state)
            state = rbac_node(state)
            state = sql_generation_node(state)
            state = sql_validation_node(state)
            state = execute_query_node(state)
            state = response_formatter_node(state)

        result = state.get("result")
        clean_result = (
            result
            if isinstance(result, list) and not (len(result) == 1 and "error" in result[0])
            else None
        )
        return {
            "final_response"      : state["final_response"],
            "conversation_history": state["conversation_history"],
            "entity_history"      : state["entity_history"],
            "sql_query"           : state.get("sql_query"),
            "result_data"         : clean_result,
        }

    # ── Normal execution (new query) ───────────────────────────────────────
    # NOTE: conversation_history and entity_history are the ONLY things that
    # persist across turns. All per-query transient state is reset fresh here.
    # entity_history is used ONLY for inference when the user omits an entity
    # (e.g. follow-up "what about West-A?" inherits the previous KPI).
    # It does NOT pre-populate resolved_filters — nodes do that themselves.
    state: HospitalState = {
        "user_query"          : query,
        "current_user"        : CURRENT_USER,

        # Session continuity: ONLY conversation + entity context carry forward
        "conversation_history": list(conversation_history) if conversation_history else [],
        "entity_history"      : dict(entity_history)       if entity_history       else {},

        # NER — reset fresh for every query
        "rephrased_query" : None,
        "kpi"             : [],
        "geography"       : None,
        "hospital"        : None,
        "department"      : None,
        "time_period"     : None,

        # Multi-geography support — reset fresh
        "_geo_list"          : [],
        "_resolved_geo_list" : [],

        # Resolution — reset fresh (NOT carried from entity_history)
        "resolved_filters": {},
        "granularity"     : None,

        # Tables — reset fresh
        "selected_tables" : [],

        # RBAC — reset fresh
        "user_role"   : None,
        "rbac_filters": {},

        # SQL — reset fresh
        "sql_query"    : None,
        "validated_sql": None,

        # Result — reset fresh
        "result"        : None,
        "final_response": None,

        # Supervisor flags — reset fresh
        "clarification_needed" : False,
        "clarification_context": None,
        "resume_from_node"     : None,
        "pending_hits"         : None,
        "workflow_complete"    : False,
    }

    state = rephrase_ner_node(state)
    state = filter_resolution_node(state)
    state = granularity_resolution_node(state)
    state = table_selection_node(state)
    state = rbac_node(state)
    state = sql_generation_node(state)
    state = sql_validation_node(state)
    state = execute_query_node(state)
    state = response_formatter_node(state)

    result = state.get("result")
    clean_result = (
        result
        if isinstance(result, list) and not (len(result) == 1 and "error" in result[0])
        else None
    )
    return {
        "final_response"      : state["final_response"],
        "conversation_history": state["conversation_history"],
        "entity_history"      : state["entity_history"],
        "sql_query"           : state.get("sql_query"),
        "result_data"         : clean_result,
    }


# =====================================================
# ENTRY POINT — Multi-turn REPL (Terminal Mode)
# =====================================================

if __name__ == "__main__":

    CURRENT_USER = input("Enter Username: ").strip()

    conversation_history: List[Dict] = []
    entity_history: Dict             = {}

    while True:

        user_query = input(
            "\nHospital Query (type 'exit' to quit): "
        ).strip()

        if user_query.lower() == "exit":
            break

        try:
            output = run_hospital_agent(
                query                = user_query,
                conversation_history = conversation_history,
                entity_history       = entity_history,
            )

            conversation_history = output["conversation_history"]
            entity_history       = output["entity_history"]

            print("\nFINAL RESULT")
            print(output["final_response"])

        except ClarificationRequiredException as clarification:
            print(f"\n{clarification.prompt}")
            for i, opt in enumerate(clarification.options, 1):
                print(f"  {i}. {opt}")
            if clarification.allow_custom_input:
                print("  (or type your own value)")

            choice = input("\nYour selection or value: ").strip()

            try:
                output = run_hospital_agent(
                    query                = user_query,
                    resume_state         = clarification.state,
                    clarification_answer = choice,
                    clarification_node   = clarification.node,
                )

                conversation_history = output["conversation_history"]
                entity_history       = output["entity_history"]

                print("\nFINAL RESULT")
                print(output["final_response"])

            except ClarificationRequiredException as clarification2:
                print(f"\nAdditional clarification needed: {clarification2.prompt}")
                for i, opt in enumerate(clarification2.options, 1):
                    print(f"  {i}. {opt}")
                if clarification2.allow_custom_input:
                    print("  (or type your own value)")

                choice2 = input("\nYour selection or value: ").strip()

                output = run_hospital_agent(
                    query                = user_query,
                    resume_state         = clarification2.state,
                    clarification_answer = choice2,
                    clarification_node   = clarification2.node,
                )

                conversation_history = output["conversation_history"]
                entity_history       = output["entity_history"]

                print("\nFINAL RESULT")
                print(output["final_response"])

            except Exception as e:
                print(f"\nAgent Error: {e}")

        except Exception as e:
            print(f"\nAgent Error: {e}")

# =====================================================
# END
# =====================================================
