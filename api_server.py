"""
FastAPI Server for Hospital Agent
Exposes the Hospital Agent workflow through REST API endpoints.
Handles clarification flows through structured responses.
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Union
import uuid
from datetime import datetime, timedelta
import sys
from pathlib import Path

# ── HTTP status codes as plain integers to avoid name collision ──────────────
HTTP_200 = 200
HTTP_400 = 400
HTTP_403 = 403
HTTP_404 = 404
HTTP_422 = 422
HTTP_500 = 500

# Add project root to path
ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))

from app.agents.hospital_agent import (
    run_hospital_agent,
    ClarificationRequiredException,
    HospitalState,
)
import app.agents.hospital_agent as agent_module

# ═══════════════════════════════════════════════════════════════════════════
# FASTAPI APP SETUP
# ═══════════════════════════════════════════════════════════════════════════

app = FastAPI(
    title="Hospital Analytics Agent API",
    description="Natural language interface for hospital analytics with interactive clarification support",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    swagger_ui_parameters={"syntaxHighlight.theme": "obsidian"},
)

# Enable CORS for Streamlit frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ═══════════════════════════════════════════════════════════════════════════
# SESSION STORAGE (In-Memory)
# ═══════════════════════════════════════════════════════════════════════════

SESSION_STORE: Dict[str, Dict[str, Any]] = {}
SESSION_TIMEOUT = timedelta(minutes=30)


def create_session(state: HospitalState, node: str) -> str:
    """Create a new session and return session_id."""
    session_id = str(uuid.uuid4())
    SESSION_STORE[session_id] = {
        "state": state,
        "node": node,
        "created_at": datetime.now(),
        "last_accessed": datetime.now(),
    }
    return session_id


def get_session(session_id: str) -> Optional[Dict]:
    """Retrieve session data, return None if expired or not found."""
    if session_id not in SESSION_STORE:
        return None
    
    session = SESSION_STORE[session_id]
    if datetime.now() - session["last_accessed"] > SESSION_TIMEOUT:
        del SESSION_STORE[session_id]
        return None
    
    session["last_accessed"] = datetime.now()
    return session


def cleanup_expired_sessions():
    """Remove expired sessions."""
    now = datetime.now()
    expired = [
        sid for sid, sess in SESSION_STORE.items()
        if now - sess["last_accessed"] > SESSION_TIMEOUT
    ]
    for sid in expired:
        del SESSION_STORE[sid]


# ═══════════════════════════════════════════════════════════════════════════
# REQUEST/RESPONSE MODELS
# ═══════════════════════════════════════════════════════════════════════════

class QueryRequest(BaseModel):
    query: str = Field(..., description="Natural language query")
    username: str = Field(..., description="Username for RBAC")
    session_id: Optional[str] = Field(None, description="Session ID for continuing conversation")


class ClarificationResponse(BaseModel):
    clarification_required: bool = Field(True, description="Indicates clarification is needed")
    prompt: str = Field(..., description="Clarification question")
    options: List[str] = Field(..., description="Available choices")
    session_id: str = Field(..., description="Session ID to use for clarification response")
    node: str = Field(..., description="Node where clarification was needed")
    allow_custom_input: bool = Field(True, description="Whether user can type a custom value in addition to picking from options")


class QueryResponse(BaseModel):
    clarification_required: bool = Field(False, description="No clarification needed")
    final_response: str = Field(..., description="Formatted answer")
    sql_query: Optional[str] = Field(None, description="Generated SQL")
    result_data: Optional[List[Dict]] = Field(None, description="Query results")
    conversation_history: List[Dict] = Field(..., description="Updated conversation")
    entity_history: Dict = Field(..., description="Resolved entities")
    session_id: Optional[str] = Field(None, description="Session ID for follow-up queries")


class ClarifyRequest(BaseModel):
    session_id: str = Field(..., description="Session ID from clarification response")
    answer: str = Field(..., description="User's selection (1-based index, typed value, or custom input)")
    conversation_history: Optional[List[Dict]] = Field(None, description="Current conversation history from client")


# ═══════════════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════════════

def _clean_sql(raw: Optional[str]) -> Optional[str]:
    """
    The LLM sometimes wraps SQL in a JSON object like:
      {"sql_query": "SELECT ...", "execution_plan": {...}}
    This strips that wrapper and returns a plain SQL string.
    """
    if not raw:
        return raw
    
    import json
    import re
    
    raw = raw.strip()
    # If it starts with { it is probably a JSON wrapper
    if raw.startswith("{"):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                for key in ("sql_query", "sql", "query"):
                    if key in parsed and isinstance(parsed[key], str):
                        return parsed[key].strip()
        except Exception:
            pass
        # Regex fallback
        m = re.search(r'"sql(?:_query)?"\s*:\s*"([^"]+)"', raw, re.DOTALL | re.IGNORECASE)
        if m:
            return m.group(1).strip()
    # Strip markdown fences
    raw = re.sub(r"```(?:sql)?", "", raw, flags=re.IGNORECASE).replace("```", "").strip()
    return raw


# ═══════════════════════════════════════════════════════════════════════════
# API ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════

@app.get("/")
async def root():
    """Root endpoint - API information."""
    return {
        "name": "Hospital Analytics Agent API",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "query": "POST /query",
            "clarify": "POST /clarify",
            "health": "GET /health",
            "status": "GET /status",
            "docs": "GET /docs",
        },
    }


@app.post("/query", response_model=Union[QueryResponse, ClarificationResponse])
async def query_agent(request: QueryRequest):
    """
    Submit a query to the Hospital Agent.
    
    Returns either:
    - QueryResponse: Complete answer with SQL and results
    - ClarificationResponse: Request for user clarification
    """
    
    # Cleanup expired sessions periodically
    cleanup_expired_sessions()
    
    # Set current user in agent module
    agent_module.CURRENT_USER = request.username
    
    # Retrieve conversation context if session_id provided
    conversation_history = []
    entity_history = {}
    
    if request.session_id:
        session = get_session(request.session_id)
        if session:
            # Continue existing conversation
            prev_state = session.get("state", {})
            conversation_history = prev_state.get("conversation_history", [])
            entity_history = prev_state.get("entity_history", {})
    
    try:
        # Run the agent
        output = run_hospital_agent(
            query=request.query,
            conversation_history=conversation_history,
            entity_history=entity_history,
        )
        
        # Success - return complete response
        # Persist conversation state so follow-up queries inherit KPI/geography
        conv_session_id = request.session_id or str(uuid.uuid4())
        SESSION_STORE[conv_session_id] = {
            "state": {
                "conversation_history": output["conversation_history"],
                "entity_history":       output["entity_history"],
            },
            "node":          None,
            "created_at":    datetime.now(),
            "last_accessed": datetime.now(),
        }

        return QueryResponse(
            clarification_required=False,
            final_response=output["final_response"],
            sql_query=_clean_sql(output.get("sql_query")),
            result_data=output.get("result_data"),
            conversation_history=output["conversation_history"],
            entity_history=output["entity_history"],
            session_id=conv_session_id,
        )
    
    except ClarificationRequiredException as clarification:
        # Agent needs clarification - save state and return options
        session_id = create_session(
            state=clarification.state,
            node=clarification.node,
        )
        
        return ClarificationResponse(
            clarification_required=True,
            prompt=clarification.prompt,
            options=clarification.options,
            session_id=session_id,
            node=clarification.node,
            allow_custom_input=getattr(clarification, "allow_custom_input", True),
        )
    
    except PermissionError as e:
        raise HTTPException(
            status_code=HTTP_403,
            detail=str(e),
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=HTTP_500,
            detail=f"Agent execution error: {str(e)}",
        )


@app.post("/clarify", response_model=Union[QueryResponse, ClarificationResponse])
async def clarify(request: ClarifyRequest):
    """
    Submit clarification answer and resume agent execution.
    
    Returns either:
    - QueryResponse: Complete answer after clarification
    - ClarificationResponse: Additional clarification needed (rare)
    """
    
    print("\n" + "="*80)
    print("CLARIFY ENDPOINT CALLED")
    print("="*80)
    print(f"Session ID: {request.session_id}")
    print(f"Answer: {request.answer}")
    
    # Retrieve session
    session = get_session(request.session_id)
    if not session:
        print("ERROR: Session not found or expired")
        raise HTTPException(
            status_code=HTTP_404,
            detail="Session not found or expired",
        )
    
    saved_state = session["state"]
    node = session["node"]
    
    print(f"Retrieved session - Node: {node}")
    
    # Get original query from state
    query = saved_state.get("user_query", "")
    print(f"Original query: {query}")
    
    try:
        print("\n--- Resuming agent execution ---")
        # Resume execution with clarification answer
        output = run_hospital_agent(
            query=query,
            resume_state=saved_state,
            clarification_answer=request.answer,
            clarification_node=node,
            conversation_history=request.conversation_history or [],
        )
        
        print("\n--- Agent execution completed ---")
        print(f"Final response length: {len(output.get('final_response', ''))}")
        print(f"SQL query: {output.get('sql_query', 'None')}")
        print(f"Result data type: {type(output.get('result_data'))}")
        print(f"Result data: {output.get('result_data')}")
        
        # Success — delete clarification session, create a new conversation session
        print(f"\n--- Deleting session {request.session_id} ---")
        del SESSION_STORE[request.session_id]

        print("\n--- Building response ---")
        cleaned_sql = _clean_sql(output.get("sql_query"))
        print(f"Cleaned SQL: {cleaned_sql}")

        # Persist conversation state so follow-up queries inherit KPI/geography
        conv_session_id = str(uuid.uuid4())
        SESSION_STORE[conv_session_id] = {
            "state": {
                "conversation_history": output["conversation_history"],
                "entity_history":       output["entity_history"],
            },
            "node":          None,
            "created_at":    datetime.now(),
            "last_accessed": datetime.now(),
        }

        response_data = {
            "clarification_required": False,
            "final_response": output["final_response"],
            "sql_query": cleaned_sql,
            "result_data": output.get("result_data"),
            "conversation_history": output["conversation_history"],
            "entity_history": output["entity_history"],
            "session_id": conv_session_id,
        }
        
        print("\n--- Response structure ---")
        for key, value in response_data.items():
            if key in ["conversation_history", "entity_history"]:
                print(f"{key}: {type(value)} with {len(value) if value else 0} items")
            elif key == "result_data":
                print(f"{key}: {type(value)} = {value}")
            elif key == "final_response":
                print(f"{key}: length={len(value) if value else 0}")
            else:
                print(f"{key}: {type(value)} = {value}")
        
        print("\n--- Creating QueryResponse object ---")
        response = QueryResponse(**response_data)
        print("✓ QueryResponse created successfully")
        
        return response
    
    except ClarificationRequiredException as clarification:
        print("\n!!! Additional clarification needed !!!")
        print(f"Node: {clarification.node}")
        print(f"Prompt: {clarification.prompt}")
        
        # Additional clarification needed - update session
        SESSION_STORE[request.session_id] = {
            "state": clarification.state,
            "node": clarification.node,
            "created_at": session["created_at"],
            "last_accessed": datetime.now(),
        }
        
        return ClarificationResponse(
            clarification_required=True,
            prompt=clarification.prompt,
            options=clarification.options,
            session_id=request.session_id,
            node=clarification.node,
            allow_custom_input=getattr(clarification, "allow_custom_input", True),
        )
    
    except PermissionError as e:
        print(f"\n!!! PermissionError: {e} !!!")
        raise HTTPException(
            status_code=HTTP_403,
            detail=str(e),
        )
    
    except Exception as e:
        print(f"\n!!! EXCEPTION OCCURRED !!!")
        print(f"Exception type: {type(e).__name__}")
        print(f"Exception message: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=HTTP_500,
            detail=f"Agent execution error: {str(e)}",
        )


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@app.get("/status")
async def get_status():
    """Status endpoint with session statistics."""
    cleanup_expired_sessions()
    return {
        "status": "running",
        "active_sessions": len(SESSION_STORE),
        "timestamp": datetime.now().isoformat(),
    }


# ═══════════════════════════════════════════════════════════════════════════
# RUN SERVER
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api_server:app",
        host="0.0.0.0",
        port=8001,  # Changed from 8000 to avoid conflict with Attu
        reload=True,
    )
