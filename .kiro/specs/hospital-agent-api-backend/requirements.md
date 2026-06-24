# Requirements Document

## Introduction

This document specifies the requirements for the Hospital Agent API Backend integration feature. The system exposes the existing 9-node Hospital Agent workflow through a FastAPI endpoint while preserving the complete agent logic and interactive clarification flow. The API enables the Streamlit frontend to communicate with the Hospital Agent backend without modifying the agent's core workflow implementation.

## Glossary

- **Hospital_Agent**: The existing 9-node agentic workflow (NER → Geography Resolution → KPI Resolution → Table Selection → RBAC → SQL Generation → SQL Validation → Query Execution → Response Formatting)
- **FastAPI_Backend**: The REST API service that wraps and manages Hospital_Agent execution
- **Streamlit_Frontend**: The web-based user interface that sends queries and receives responses
- **Clarification_Request**: An interactive step where Hospital_Agent requires user input to resolve ambiguous entities (geography, KPI)
- **Agent_State**: The complete state of Hospital_Agent including conversation_history, entity_history, and resolved entities
- **Session_Manager**: Component responsible for persisting Agent_State across multiple API calls
- **Input_Interceptor**: Component that captures input() calls from Hospital_Agent and converts them to API responses
- **Workflow_Node**: One of the 9 processing steps in Hospital_Agent pipeline
- **RBAC_Enforcement**: Role-based access control validation performed by Hospital_Agent
- **Milvus**: Vector database used by Hospital_Agent for entity resolution
- **Supervisor_Agent**: LLM-based decision controller within Hospital_Agent that evaluates candidates and manages clarifications

## Requirements

### Requirement 1: FastAPI Endpoint for Query Submission

**User Story:** As a Streamlit_Frontend, I want to submit a user query to FastAPI_Backend, so that Hospital_Agent can process the query and return results.

#### Acceptance Criteria

1. THE FastAPI_Backend SHALL expose a POST endpoint at `/query` accepting JSON payload with `query` (string), `username` (string), and optional `session_id` (string)
2. WHEN a valid query request is received, THE FastAPI_Backend SHALL invoke Hospital_Agent with the provided query and username
3. WHEN Hospital_Agent completes successfully without clarification, THE FastAPI_Backend SHALL return HTTP 200 with JSON containing `final_response`, `sql_query`, `result_data`, `conversation_history`, `entity_history`, and `session_id`
4. WHEN Hospital_Agent requires clarification, THE FastAPI_Backend SHALL return HTTP 200 with JSON containing `clarification_required: true`, `clarification_prompt`, `clarification_options`, `session_id`, and `workflow_state`
5. IF the username is invalid or not found, THEN THE FastAPI_Backend SHALL return HTTP 400 with error message
6. IF Hospital_Agent raises a PermissionError (RBAC violation), THEN THE FastAPI_Backend SHALL return HTTP 403 with the permission denial message
7. IF Hospital_Agent raises any other exception, THEN THE FastAPI_Backend SHALL return HTTP 500 with error details

### Requirement 2: Session State Persistence

**User Story:** As a FastAPI_Backend, I want to persist Agent_State across multiple API calls, so that multi-turn conversations and clarification flows can be maintained.

#### Acceptance Criteria

1. THE Session_Manager SHALL generate a unique session_id for each new query request without a session_id
2. THE Session_Manager SHALL store Agent_State indexed by session_id
3. WHEN a query request includes a session_id, THE Session_Manager SHALL retrieve the corresponding Agent_State
4. THE Session_Manager SHALL preserve conversation_history, entity_history, resolved_filters, granularity, and pending workflow state
5. WHEN Agent_State is not found for a provided session_id, THE FastAPI_Backend SHALL return HTTP 404 with error message "Session not found or expired"
6. THE Session_Manager SHALL expire and remove Agent_State after 30 minutes of inactivity
7. THE Session_Manager SHALL support concurrent access from multiple users without state corruption

### Requirement 3: Clarification Exception Handling in Agent

**User Story:** As a Hospital_Agent, I want to raise ClarificationRequiredException when user input is needed, so that FastAPI_Backend can return clarification requests to Streamlit_Frontend without blocking execution.

#### Acceptance Criteria

1. THE Hospital_Agent SHALL raise ClarificationRequiredException containing prompt, options, and state_snapshot when clarification is needed
2. THE ClarificationRequiredException SHALL include the current node name where clarification was triggered
3. THE ClarificationRequiredException SHALL include all captured options printed by the agent before the clarification point
4. THE Hospital_Agent SHALL preserve Agent_State in the exception payload for FastAPI_Backend to store
5. WHEN ClarificationRequiredException is raised, THE FastAPI_Backend SHALL serialize Agent_State and store it with a unique session_id
6. FOR ALL clarification scenarios (missing geography, ambiguous geography, missing KPI, ambiguous KPI), THE Hospital_Agent SHALL raise ClarificationRequiredException
7. THE Hospital_Agent SHALL NOT call input() directly - all clarification flows use the exception mechanism

### Requirement 4: Clarification Response Handling

**User Story:** As a Streamlit_Frontend, I want to submit a clarification answer to FastAPI_Backend, so that Hospital_Agent can resume execution from the interrupted point.

#### Acceptance Criteria

1. THE FastAPI_Backend SHALL expose a POST endpoint at `/clarify` accepting JSON payload with `session_id` (string) and `answer` (string or integer)
2. WHEN a clarify request is received, THE FastAPI_Backend SHALL retrieve Agent_State using the session_id
3. THE FastAPI_Backend SHALL inject the clarification answer into Hospital_Agent's execution context
4. THE FastAPI_Backend SHALL resume Hospital_Agent execution from the interrupted Workflow_Node
5. WHEN Hospital_Agent completes after clarification, THE FastAPI_Backend SHALL return HTTP 200 with the complete response (same schema as Requirement 1.3)
6. WHEN Hospital_Agent requires additional clarification after resuming, THE FastAPI_Backend SHALL return HTTP 200 with another clarification_required response (same schema as Requirement 1.4)
7. IF the session_id is invalid or expired, THEN THE FastAPI_Backend SHALL return HTTP 404 with error message

### Requirement 5: Workflow State Preservation

**User Story:** As a FastAPI_Backend, I want to preserve Hospital_Agent workflow state during clarification interruptions, so that execution resumes correctly without data loss.

#### Acceptance Criteria

1. THE FastAPI_Backend SHALL capture the current Workflow_Node name when clarification is needed
2. THE FastAPI_Backend SHALL preserve all extracted entities (kpi, geography, hospital, department, time_period) in Agent_State
3. THE FastAPI_Backend SHALL preserve resolved_filters, granularity, selected_tables, rbac_filters, sql_query, and validated_sql in Agent_State
4. THE FastAPI_Backend SHALL preserve conversation_history and entity_history across clarification cycles
5. WHEN resuming after clarification, THE FastAPI_Backend SHALL restore Agent_State exactly as it was at interruption
6. THE FastAPI_Backend SHALL continue Hospital_Agent execution from the next logical step after receiving clarification answer
7. FOR ALL 9 Workflow_Nodes, THE FastAPI_Backend SHALL correctly preserve and restore state during interruptions

### Requirement 6: API-Native Clarification Handling

**User Story:** As a Hospital_Agent, I want to raise explicit clarification exceptions instead of calling input(), so that I can integrate seamlessly with API-based frontends while preserving the complete workflow logic.

#### Acceptance Criteria

1. THE Hospital_Agent SHALL define a ClarificationRequiredException containing clarification_prompt, options, and current state
2. WHEN clarification is needed, THE Hospital_Agent SHALL raise ClarificationRequiredException instead of calling input()
3. THE Hospital_Agent SHALL preserve the 9-node pipeline execution order
4. THE Hospital_Agent SHALL NOT change how it calls Milvus, LLM, or database services
5. THE Hospital_Agent SHALL provide methods to serialize and deserialize Agent_State for session storage
6. THE Hospital_Agent SHALL support resuming execution from a saved state after clarification is resolved
7. THE Hospital_Agent SHALL maintain backward compatibility with the existing workflow logic (all nodes function identically)

### Requirement 7: RBAC and Security Enforcement

**User Story:** As a FastAPI_Backend, I want to enforce RBAC policies through Hospital_Agent, so that users only access data they are authorized to view.

#### Acceptance Criteria

1. THE FastAPI_Backend SHALL validate that the username exists in the users table before invoking Hospital_Agent
2. THE FastAPI_Backend SHALL inject CURRENT_USER into Hospital_Agent's global context before execution
3. THE Hospital_Agent SHALL enforce RBAC rules at Node 5 (rbac_node) without any modifications from FastAPI_Backend
4. WHEN Hospital_Agent raises PermissionError, THE FastAPI_Backend SHALL return HTTP 403 with the original permission denial message
5. THE FastAPI_Backend SHALL NOT bypass, modify, or relax any RBAC constraints enforced by Hospital_Agent
6. THE FastAPI_Backend SHALL preserve user role, zone, state, and hospital restrictions exactly as Hospital_Agent implements them
7. FOR ALL query requests, THE FastAPI_Backend SHALL enforce RBAC through Hospital_Agent without exception

### Requirement 8: Complete Response Data Return

**User Story:** As a Streamlit_Frontend, I want to receive complete query results from FastAPI_Backend, so that I can display SQL, data, and formatted responses to users.

#### Acceptance Criteria

1. WHEN Hospital_Agent completes successfully, THE FastAPI_Backend SHALL return the final_response text
2. THE FastAPI_Backend SHALL return the generated sql_query from Node 6 (sql_generation_node)
3. THE FastAPI_Backend SHALL return the result_data as a JSON array of row objects from Node 8 (execute_query_node)
4. THE FastAPI_Backend SHALL return the updated conversation_history as a JSON array of message objects
5. THE FastAPI_Backend SHALL return the updated entity_history as a JSON object containing resolved entities
6. THE FastAPI_Backend SHALL return the session_id for future requests in the same conversation
7. THE FastAPI_Backend SHALL limit result_data to 1000 rows to prevent payload size issues

### Requirement 9: Error Handling and Logging

**User Story:** As a system administrator, I want FastAPI_Backend to log detailed error information, so that I can diagnose and resolve issues quickly.

#### Acceptance Criteria

1. THE FastAPI_Backend SHALL log all incoming query requests with timestamp, username, and query text
2. THE FastAPI_Backend SHALL log all clarification interruptions with session_id, prompt, and options
3. WHEN Hospital_Agent raises an exception, THE FastAPI_Backend SHALL log the full stack trace
4. THE FastAPI_Backend SHALL log RBAC permission denials with username, role, and requested filters
5. THE FastAPI_Backend SHALL log SQL generation, validation, and execution events
6. THE FastAPI_Backend SHALL log session creation, retrieval, and expiration events
7. THE FastAPI_Backend SHALL use structured logging with severity levels (INFO, WARNING, ERROR)

### Requirement 10: Concurrent Request Handling

**User Story:** As a FastAPI_Backend, I want to handle multiple concurrent requests from different users, so that the system can serve multiple Streamlit_Frontend instances simultaneously.

#### Acceptance Criteria

1. THE FastAPI_Backend SHALL process query requests asynchronously using FastAPI's async capabilities
2. THE Session_Manager SHALL use thread-safe data structures for Agent_State storage
3. THE FastAPI_Backend SHALL isolate Hospital_Agent execution per request using separate process or thread contexts
4. WHEN multiple users submit queries simultaneously, THE FastAPI_Backend SHALL process them without state corruption
5. THE FastAPI_Backend SHALL maintain independent session_id spaces for different users
6. THE FastAPI_Backend SHALL handle at least 10 concurrent requests without performance degradation
7. THE FastAPI_Backend SHALL prevent race conditions in Agent_State updates during clarification flows

### Requirement 11: Health and Status Endpoints

**User Story:** As a system administrator, I want FastAPI_Backend to expose health check endpoints, so that I can monitor service availability.

#### Acceptance Criteria

1. THE FastAPI_Backend SHALL expose a GET endpoint at `/health` returning HTTP 200 with JSON `{"status": "healthy"}`
2. THE FastAPI_Backend SHALL expose a GET endpoint at `/status` returning HTTP 200 with JSON containing active_sessions count, uptime, and service version
3. WHEN Milvus connection is unavailable, THE `/health` endpoint SHALL return HTTP 503 with error details
4. WHEN PostgreSQL connection is unavailable, THE `/health` endpoint SHALL return HTTP 503 with error details
5. WHEN LLM client (OpenRouter) is unavailable, THE `/health` endpoint SHALL return HTTP 503 with error details
6. THE `/status` endpoint SHALL include the number of expired sessions cleaned up in the last hour
7. THE FastAPI_Backend SHALL respond to `/health` requests within 500ms

### Requirement 12: API Request and Response Schema Validation

**User Story:** As a Streamlit_Frontend developer, I want FastAPI_Backend to validate request and response schemas, so that I receive clear error messages for malformed requests.

#### Acceptance Criteria

1. THE FastAPI_Backend SHALL define Pydantic models for `/query` request payload (QueryRequest)
2. THE FastAPI_Backend SHALL define Pydantic models for `/query` response payloads (QueryResponse, ClarificationResponse)
3. THE FastAPI_Backend SHALL define Pydantic models for `/clarify` request payload (ClarifyRequest)
4. WHEN a request is missing required fields, THE FastAPI_Backend SHALL return HTTP 422 with validation error details
5. WHEN a request contains invalid field types, THE FastAPI_Backend SHALL return HTTP 422 with validation error details
6. THE FastAPI_Backend SHALL validate that `answer` in ClarifyRequest is either a string or integer
7. THE FastAPI_Backend SHALL document all schemas using OpenAPI/Swagger annotations

