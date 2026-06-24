"""
Hospital Analytics AI — Streamlit Frontend
Communicates with FastAPI backend on http://localhost:8001
"""

import streamlit as st
import requests
import pandas as pd
from typing import Dict, Optional

# ═══════════════════════════════════════════════════════════════════════════
# CONFIG
# ═══════════════════════════════════════════════════════════════════════════

API_BASE_URL = "http://localhost:8001"

st.set_page_config(
    page_title="Hospital Analytics AI",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── global ── */
[data-testid="stAppViewContainer"] { background: #0f1117; }
[data-testid="stSidebar"]          { background: #161b22; border-right: 1px solid #30363d; }

/* ── login card ── */
.login-card {
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 12px;
    padding: 2.5rem 2rem;
    max-width: 400px;
    margin: 6rem auto 0;
}
.login-title {
    font-size: 1.6rem;
    font-weight: 700;
    color: #e6edf3;
    text-align: center;
    margin-bottom: 0.25rem;
}
.login-sub {
    font-size: 0.85rem;
    color: #8b949e;
    text-align: center;
    margin-bottom: 1.8rem;
}

/* ── user chip ── */
.user-chip {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: #21262d;
    border: 1px solid #30363d;
    border-radius: 20px;
    padding: 6px 14px;
    font-size: 0.85rem;
    color: #e6edf3;
    margin-bottom: 1rem;
}
.role-badge {
    background: #1f6feb;
    color: #fff;
    font-size: 0.7rem;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 10px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

/* ── entity pill ── */
.entity-pill {
    display: inline-block;
    background: #21262d;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 3px 10px;
    font-size: 0.78rem;
    color: #8b949e;
    margin: 2px 0;
}
.entity-value { color: #58a6ff; font-weight: 600; }

/* ── chat messages ── */
[data-testid="stChatMessage"] { border-radius: 10px; margin-bottom: 0.5rem; }

/* ── clarification box ── */
.clarify-box {
    background: #161b22;
    border: 1px solid #388bfd66;
    border-left: 4px solid #388bfd;
    border-radius: 8px;
    padding: 1rem 1.2rem;
    margin: 0.75rem 0;
}
.clarify-title { color: #58a6ff; font-weight: 600; margin-bottom: 0.5rem; }

/* ── stat card ── */
.stat-card {
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 8px;
    padding: 0.9rem 1rem;
    text-align: center;
    margin-bottom: 0.5rem;
}
.stat-value { font-size: 1.4rem; font-weight: 700; color: #58a6ff; }
.stat-label { font-size: 0.75rem; color: #8b949e; margin-top: 2px; }

/* ── hint chips ── */
.hint-chip {
    display: inline-block;
    background: #21262d;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 0.8rem;
    color: #8b949e;
    margin: 3px;
    cursor: pointer;
}
</style>
""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════
# SESSION STATE INIT
# ═══════════════════════════════════════════════════════════════════════════

defaults = {
    "authenticated":        False,
    "username":             None,
    "messages":             [],
    "conversation_history": [],
    "entity_history":       {},
    "session_id":           None,
    "pending_clarification":None,
    "query_count":          0,
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ═══════════════════════════════════════════════════════════════════════════
# KNOWN USERS  (for display only — auth is handled by API RBAC)
# ═══════════════════════════════════════════════════════════════════════════

KNOWN_USERS = {
    "david":  {"role": "Admin",            "access": "All Hospitals"},
    "jai":    {"role": "Hospital Manager", "access": "Apollo Chennai"},
    "ram":    {"role": "Regional Manager", "access": "South Zone"},
    "kumar":  {"role": "Doctor",           "access": "Apollo Chennai"},
    "priya":  {"role": "Doctor",           "access": "Apollo Madurai"},
    "suresh": {"role": "Analyst",          "access": "Apollo Mumbai"},
    "anitha": {"role": "Hospital Manager", "access": "Apollo Pune"},
    "ravi":   {"role": "Regional Manager", "access": "North Zone"},
    "meena":  {"role": "Doctor",           "access": "Apollo Delhi"},
    "arun":   {"role": "Analyst",          "access": "Apollo Kolkata"},
}

SAMPLE_QUERIES = [
    "Show revenue and admissions for West-A zone in January",
    "How many admissions in North-A zone?",
    "Total discharges for Apollo Bangalore",
    "Revenue and occupancy rate for Tamil Nadu state",
    "Show revenue, admissions and discharges for East-A zone",
]

# ═══════════════════════════════════════════════════════════════════════════
# API HELPERS
# ═══════════════════════════════════════════════════════════════════════════

def api_query(query: str, username: str, session_id: Optional[str] = None) -> Dict:
    resp = requests.post(
        f"{API_BASE_URL}/query",
        json={"query": query, "username": username, "session_id": session_id},
        timeout=120,
    )
    if resp.status_code == 200:
        return resp.json()
    if resp.status_code == 403:
        raise PermissionError(resp.json().get("detail", "Access Denied"))
    raise Exception(resp.json().get("detail", f"HTTP {resp.status_code}"))


def api_clarify(session_id: str, answer: str, conversation_history: Optional[list] = None) -> Dict:
    resp = requests.post(
        f"{API_BASE_URL}/clarify",
        json={
            "session_id": session_id,
            "answer": answer,
            "conversation_history": conversation_history or [],
        },
        timeout=120,
    )
    if resp.status_code == 200:
        return resp.json()
    if resp.status_code == 403:
        raise PermissionError(resp.json().get("detail", "Access Denied"))
    if resp.status_code == 404:
        raise Exception("Session expired — please start a new query.")
    raise Exception(resp.json().get("detail", f"HTTP {resp.status_code}"))


def api_health() -> bool:
    try:
        r = requests.get(f"{API_BASE_URL}/health", timeout=3)
        return r.status_code == 200
    except Exception:
        return False

# ═══════════════════════════════════════════════════════════════════════════
# LOGIN PAGE
# ═══════════════════════════════════════════════════════════════════════════

def render_login():
    st.markdown("""
    <div class="login-card">
        <div class="login-title">🏥 Hospital Analytics AI</div>
        <div class="login-sub">Sign in to access your analytics dashboard</div>
    </div>
    """, unsafe_allow_html=True)

    # Center the form
    _, col, _ = st.columns([1, 1.6, 1])
    with col:
        st.markdown("<div style='height:1rem'></div>", unsafe_allow_html=True)
        username = st.text_input(
            "Username",
            placeholder="e.g., david, jai, ram, kumar…",
            label_visibility="collapsed",
        )

        # Show known users as quick-select chips
        st.markdown("<div style='margin:6px 0 10px;color:#8b949e;font-size:0.78rem'>Quick select:</div>", unsafe_allow_html=True)
        chip_cols = st.columns(5)
        for i, name in enumerate(KNOWN_USERS):
            with chip_cols[i % 5]:
                if st.button(name, key=f"chip_{name}", use_container_width=True):
                    st.session_state._login_name = name
                    st.rerun()

        # Apply chip selection
        if hasattr(st.session_state, "_login_name"):
            username = st.session_state._login_name

        st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
        if st.button("Sign In →", use_container_width=True, type="primary"):
            _do_login(username)

        # API status
        healthy = api_health()
        status_color = "#3fb950" if healthy else "#f85149"
        status_text  = "API Connected" if healthy else "API Offline"
        st.markdown(
            f"<div style='text-align:center;margin-top:1rem;font-size:0.75rem;color:{status_color}'>● {status_text}</div>",
            unsafe_allow_html=True,
        )


def _do_login(username: str):
    username = username.strip().lower()
    if not username:
        st.error("Enter a username to continue.")
        return
    st.session_state.authenticated = True
    st.session_state.username      = username
    if hasattr(st.session_state, "_login_name"):
        del st.session_state._login_name
    st.rerun()

# ═══════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ═══════════════════════════════════════════════════════════════════════════

def render_sidebar():
    username = st.session_state.username
    info     = KNOWN_USERS.get(username, {"role": "User", "access": "—"})

    with st.sidebar:
        # ── user card ──────────────────────────────────────────────────────
        st.markdown(f"""
        <div class="user-chip">
            👤 <strong>{username}</strong>
            <span class="role-badge">{info['role']}</span>
        </div>
        <div style="font-size:0.78rem;color:#8b949e;margin-bottom:1.2rem">
            Access: {info['access']}
        </div>
        """, unsafe_allow_html=True)

        st.divider()

        # ── stats ──────────────────────────────────────────────────────────
        st.markdown("<div style='font-size:0.8rem;color:#8b949e;font-weight:600;margin-bottom:0.5rem'>SESSION</div>", unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"""
            <div class="stat-card">
                <div class="stat-value">{st.session_state.query_count}</div>
                <div class="stat-label">Queries</div>
            </div>""", unsafe_allow_html=True)
        with c2:
            msgs = len([m for m in st.session_state.messages if m["role"] == "assistant"])
            st.markdown(f"""
            <div class="stat-card">
                <div class="stat-value">{msgs}</div>
                <div class="stat-label">Responses</div>
            </div>""", unsafe_allow_html=True)

        # ── resolved entities ──────────────────────────────────────────────
        eh = {
            k: v for k, v in st.session_state.entity_history.items()
            if v and k not in ("kpi_table", "kpi_column")
        }
        if eh:
            st.divider()
            st.markdown("<div style='font-size:0.8rem;color:#8b949e;font-weight:600;margin-bottom:0.5rem'>CONTEXT</div>", unsafe_allow_html=True)
            for k, v in eh.items():
                st.markdown(f"""
                <div class="entity-pill">
                    {k}: <span class="entity-value">{v}</span>
                </div><br>""", unsafe_allow_html=True)

        # ── sample queries ─────────────────────────────────────────────────
        st.divider()
        st.markdown("<div style='font-size:0.8rem;color:#8b949e;font-weight:600;margin-bottom:0.5rem'>SAMPLE QUERIES</div>", unsafe_allow_html=True)
        for q in SAMPLE_QUERIES:
            if st.button(q, key=f"sample_{q}", use_container_width=True):
                handle_query(q)

        st.divider()

        col1, col2 = st.columns(2)
        with col1:
            if st.button("🗑️ Clear", use_container_width=True):
                st.session_state.messages             = []
                st.session_state.conversation_history = []
                st.session_state.entity_history       = {}
                st.session_state.session_id           = None
                st.session_state.pending_clarification= None
                st.session_state.query_count          = 0
                st.rerun()
        with col2:
            if st.button("🚪 Logout", use_container_width=True):
                for k in list(st.session_state.keys()):
                    del st.session_state[k]
                st.rerun()

# ═══════════════════════════════════════════════════════════════════════════
# CHAT MESSAGES RENDERER
# ═══════════════════════════════════════════════════════════════════════════

def render_messages():
    for msg in st.session_state.messages:
        avatar = "🧑" if msg["role"] == "user" else "🏥"
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(msg["content"])

            # SQL expander
            if msg.get("sql"):
                # Multiple SQL statements separated by ";;"
                sql_parts = [p.strip() for p in msg["sql"].split(";;") if p.strip()]
                if len(sql_parts) == 1:
                    with st.expander("🗄️ View SQL", expanded=False):
                        st.code(sql_parts[0], language="sql")
                else:
                    with st.expander(f"🗄️ View SQL ({len(sql_parts)} queries)", expanded=False):
                        for i, sql in enumerate(sql_parts, 1):
                            st.markdown(f"**Query {i}:**")
                            st.code(sql, language="sql")

            # Data table (multi-KPI aware)
            if msg.get("result") and isinstance(msg["result"], list) and len(msg["result"]) > 0:
                df_all = pd.DataFrame(msg["result"])

                # If _kpi column exists, split by KPI
                if "_kpi" in df_all.columns:
                    kpi_groups = df_all.groupby("_kpi")
                    with st.expander(f"📊 View Data — {len(df_all)} row(s)", expanded=False):
                        for kpi_name, kpi_df in kpi_groups:
                            st.markdown(f"**{kpi_name}**")
                            display_df = kpi_df.drop(columns=["_kpi"], errors="ignore")
                            st.dataframe(display_df, use_container_width=True)
                else:
                    with st.expander(f"📊 View Data — {len(df_all)} row(s)", expanded=False):
                        st.dataframe(df_all, use_container_width=True)


# ═══════════════════════════════════════════════════════════════════════════
# CLARIFICATION WIDGET
# ═══════════════════════════════════════════════════════════════════════════

def render_clarification():
    clarification = st.session_state.pending_clarification
    if not clarification:
        return

    allow_custom = clarification.get("allow_custom_input", True)
    options      = clarification["options"]

    st.markdown(f"""
    <div class="clarify-box">
        <div class="clarify-title">🤔 {clarification['prompt']}</div>
        <div style="font-size:0.82rem;color:#8b949e">
            Select one of the options below{" or type your own value" if allow_custom else ""}:
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Detect structured options (prefixed with "Zone: ", "Hospital: ", "State: ") ──
    zone_opts     = [(i+1, o) for i, o in enumerate(options) if o.startswith("Zone: ")]
    hospital_opts = [(i+1, o) for i, o in enumerate(options) if o.startswith("Hospital: ")]
    state_opts    = [(i+1, o) for i, o in enumerate(options) if o.startswith("State: ")]
    other_opts    = [(i+1, o) for i, o in enumerate(options)
                     if not any(o.startswith(p) for p in ("Zone: ", "Hospital: ", "State: "))]

    def _render_option_group(label: str, icon: str, group: List):
        if not group:
            return
        st.markdown(
            f"<div style='font-size:0.8rem;font-weight:600;color:#8b949e;"
            f"margin:0.75rem 0 0.35rem'>{icon} {label}</div>",
            unsafe_allow_html=True,
        )
        for row_start in range(0, len(group), 3):
            row_items = group[row_start:row_start + 3]
            cols = st.columns(len(row_items))
            for col, (idx, opt) in zip(cols, row_items):
                # Show just the value without the prefix in the button label
                label_text = opt.split(": ", 1)[-1] if ": " in opt else opt
                with col:
                    # Send the full prefixed option text so backend strips prefix
                    # correctly regardless of index position
                    if st.button(
                        label_text,
                        key=f"clarify_{idx}_{opt}",
                        use_container_width=True,
                    ):
                        handle_clarification(opt)   # send "Zone: South-A" etc.
                        st.rerun()

    # Render grouped sections
    _render_option_group("Zones",     "🗺️",  zone_opts)
    _render_option_group("Hospitals", "🏥",  hospital_opts)
    _render_option_group("States",    "📍",  state_opts)
    _render_option_group("Options",   "📋",  other_opts)

    # ── Custom input box ───────────────────────────────────────────────────
    if allow_custom:
        st.markdown(
            "<div style='margin-top:0.75rem;font-size:0.8rem;color:#8b949e'>"
            "Or type a custom value:</div>",
            unsafe_allow_html=True,
        )
        custom_val = st.text_input(
            "Custom value",
            key="clarify_custom_input",
            label_visibility="collapsed",
            placeholder="Type zone, hospital, or state name and press Enter…",
        )
        if custom_val and custom_val.strip():
            handle_clarification(custom_val.strip())


# ═══════════════════════════════════════════════════════════════════════════
# QUERY HANDLER
# ═══════════════════════════════════════════════════════════════════════════

def handle_query(query: str):
    st.session_state.messages.append({"role": "user", "content": query})
    st.session_state.query_count += 1

    with st.spinner("Thinking…"):
        try:
            resp = api_query(
                query=query,
                username=st.session_state.username,
                session_id=st.session_state.session_id,
            )
            _process_response(resp)

        except PermissionError as e:
            st.session_state.messages.append({
                "role":    "assistant",
                "content": f"⛔ **Access Denied**\n\n{e}",
            })

        except Exception as e:
            st.session_state.messages.append({
                "role":    "assistant",
                "content": f"❌ **Error:** {e}",
            })

    st.rerun()


def handle_clarification(answer: str):
    """
    Handle clarification — answer is either:
    - A prefixed option text: "Zone: South-A", "Hospital: Apollo Chennai"
    - A 1-based index string: "3"
    - A custom typed value: "South-B"
    """
    clarification = st.session_state.pending_clarification

    # Determine a clean display label for the chat message
    def _strip_prefix(s: str) -> str:
        for p in ("Zone: ", "Hospital: ", "State: "):
            if s.startswith(p):
                return s[len(p):]
        return s

    display_label = f"✅ **{_strip_prefix(answer.strip())}**"

    st.session_state.messages.append({
        "role":    "user",
        "content": display_label,
    })

    with st.spinner("Processing your selection…"):
        try:
            resp = api_clarify(
                session_id=clarification["session_id"],
                answer=answer.strip(),
                conversation_history=st.session_state.conversation_history,
            )
            st.session_state.pending_clarification = None
            _process_response(resp)

        except PermissionError as e:
            st.session_state.pending_clarification = None
            st.session_state.messages.append({
                "role":    "assistant",
                "content": f"⛔ **Access Denied**\n\n{e}",
            })

        except Exception as e:
            st.session_state.pending_clarification = None
            st.session_state.messages.append({
                "role":    "assistant",
                "content": f"❌ **Error:** {e}",
            })

    st.rerun()


def _process_response(resp: Dict):
    """Dispatch a QueryResponse or ClarificationResponse."""
    if resp.get("clarification_required"):
        # Agent needs more info
        st.session_state.pending_clarification = resp
        st.session_state.messages.append({
            "role":    "assistant",
            "content": f"🤔 **{resp['prompt']}**\n\nPlease choose one of the options below.",
        })
    else:
        # Complete answer
        st.session_state.messages.append({
            "role":    "assistant",
            "content": resp["final_response"],
            "sql":     resp.get("sql_query"),
            "result":  resp.get("result_data"),
        })
        st.session_state.conversation_history = resp.get("conversation_history", [])
        st.session_state.entity_history       = resp.get("entity_history", {})
        st.session_state.session_id           = resp.get("session_id")

# ═══════════════════════════════════════════════════════════════════════════
# MAIN CHAT PAGE
# ═══════════════════════════════════════════════════════════════════════════

def render_chat():
    render_sidebar()

    # ── header ────────────────────────────────────────────────────────────
    c1, c2 = st.columns([6, 1])
    with c1:
        st.markdown("## 🏥 Hospital Analytics AI")
        st.caption("Ask questions about hospital KPIs, metrics, and performance data.")
    with c2:
        healthy = api_health()
        color   = "#3fb950" if healthy else "#f85149"
        label   = "API ●" if healthy else "API "
        st.markdown(f"<div style='margin-top:1.5rem;text-align:right;color:{color};font-size:0.8rem'>{label}</div>", unsafe_allow_html=True)

    st.divider()

    # ── welcome (empty state) ─────────────────────────────────────────────
    if not st.session_state.messages:
        username = st.session_state.username
        info = KNOWN_USERS.get(username, {"role": "User", "access": "All"})
        st.markdown(f"""
        <div style="text-align:center;padding:3rem 1rem 1rem;">
            <div style="font-size:3rem;margin-bottom:1rem">🏥</div>
            <div style="font-size:1.3rem;color:#e6edf3;font-weight:600">
                Welcome, {username.capitalize()}
            </div>
            <div style="font-size:0.9rem;color:#8b949e;margin-top:0.4rem">
                {info['role']} &nbsp;·&nbsp; Access: {info['access']}
            </div>
            <div style="font-size:0.82rem;color:#8b949e;margin-top:1.5rem">
                Try a sample query from the sidebar, or type your own below.
            </div>
        </div>
        """, unsafe_allow_html=True)
    else:
        # ── render message history ─────────────────────────────────────────
        render_messages()

    # ── clarification widget (shown above input) ──────────────────────────
    if st.session_state.pending_clarification:
        render_clarification()

    # ── chat input ────────────────────────────────────────────────────────
    placeholder = (
        "Waiting for your selection above…"
        if st.session_state.pending_clarification
        else "Ask about hospital metrics, KPIs, or performance…"
    )
    query = st.chat_input(
        placeholder,
        disabled=bool(st.session_state.pending_clarification),
    )
    if query:
        handle_query(query)


# ═══════════════════════════════════════════════════════════════════════════
# ENTRYPOINT
# ═══════════════════════════════════════════════════════════════════════════

if not st.session_state.authenticated:
    render_login()
else:
    render_chat()
