# CredAxis — Technical Documentation

> Agentic Credit Decisioning System for Corporate Loans  
> Stack: FastAPI · LangGraph · Gemini · PostgreSQL · Redis · Next.js 19

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [High-Level Architecture](#2-high-level-architecture)
3. [Repository Structure](#3-repository-structure)
4. [Backend](#4-backend)
   - 4.1 [Stack & Dependencies](#41-stack--dependencies)
   - 4.2 [Configuration](#42-configuration)
   - 4.3 [Database Models](#43-database-models)
   - 4.4 [Database Migrations](#44-database-migrations)
   - 4.5 [API Endpoints](#45-api-endpoints)
   - 4.6 [Service Layer](#46-service-layer)
   - 4.7 [CRUD Layer](#47-crud-layer)
5. [Agentic Pipeline (LangGraph)](#5-agentic-pipeline-langgraph)
   - 5.1 [Graphs](#51-graphs)
   - 5.2 [State Object](#52-state-object)
   - 5.3 [Node Reference](#53-node-reference)
   - 5.4 [HITL Interrupt Mechanism](#54-hitl-interrupt-mechanism)
   - 5.5 [AgentExecutor](#55-agentexecutor)
6. [Risk Engine](#6-risk-engine)
   - 6.1 [Scoring Model](#61-scoring-model)
   - 6.2 [Feature Weights](#62-feature-weights)
   - 6.3 [Feature Normalization](#63-feature-normalization)
   - 6.4 [Output Format](#64-output-format)
7. [Storage](#7-storage)
8. [Frontend](#8-frontend)
   - 8.1 [Stack & Dependencies](#81-stack--dependencies)
   - 8.2 [Pages & Routing](#82-pages--routing)
   - 8.3 [API Client](#83-api-client)
   - 8.4 [Type Definitions](#84-type-definitions)
   - 8.5 [Component Library](#85-component-library)
   - 8.6 [Agent Timeline Page](#86-agent-timeline-page)
9. [Application Lifecycle](#9-application-lifecycle)
10. [Running Locally](#10-running-locally)
11. [Docker Deployment](#11-docker-deployment)
12. [Environment Variables Reference](#12-environment-variables-reference)

---

## 1. Project Overview

CredAxis is an end-to-end agentic credit decisioning platform for corporate loan underwriting. It automates the full credit analysis pipeline using an LLM-assisted multi-step agent graph (LangGraph), a deterministic risk scoring engine, and a loan officer–facing web UI.

**Core capabilities:**

| Capability | Description |
|---|---|
| Document ingestion | Upload PDFs, images, spreadsheets per application |
| Agentic analysis | 8-node LangGraph pipeline: detection → extraction → validation → research → qualitative → feature engineering → risk scoring → CAM generation |
| Deterministic risk scoring | Weighted feature model, no LLM — reproducible, auditable |
| HITL (Human-in-the-Loop) | Agent interrupts mid-pipeline; loan officer corrects features; pipeline resumes |
| Version control | Every analysis run or control-mode modification creates a numbered `DecisionVersion` |
| Control mode | Officer sends a natural-language instruction via chat → agent re-scores and creates a new version |
| Approval workflow | Officer approves or rejects any pending version |

---

## 2. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Browser (Next.js)                     │
│  Dashboard → New Application → Agent Timeline → Chat         │
└────────────────────────┬────────────────────────────────────┘
                         │  HTTP / REST  (polling every 2–5s)
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                  FastAPI  (port 8000)                        │
│  /api/v1/applications/*                                     │
│                                                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │  Service     │  │  CRUD        │  │  Storage         │  │
│  │  Layer       │  │  Layer       │  │  (local / S3)    │  │
│  └──────┬───────┘  └──────┬───────┘  └──────────────────┘  │
│         │                 │                                  │
│  ┌──────▼───────────────────────────────────────────────┐   │
│  │              AgentExecutor  (async background task)  │   │
│  │                                                      │   │
│  │  ┌─────────────────────────────────────────────────┐ │   │
│  │  │           LangGraph StateGraph                  │ │   │
│  │  │  doc_detect → extract → validate → research →  │ │   │
│  │  │  qualitative → feature_eng → risk → cam        │ │   │
│  │  └───────────────────────┬─────────────────────────┘ │   │
│  │                          │                            │   │
│  │            ┌─────────────▼──────────────┐            │   │
│  │            │   Risk Engine (pure Python) │            │   │
│  │            │   calculate_risk(features)  │            │   │
│  │            └────────────────────────────┘            │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────┬──────────────────────────────────────┘
                       │
          ┌────────────┴─────────────┐
          ▼                          ▼
  PostgreSQL (port 5432)       Redis (port 6379)
  - applications               - LangGraph checkpointer
  - decision_versions          - Application locks
  - agent_step_logs            - Thread state cache
  - chat_messages
  - risk_features
```

**Request flow for a new application:**

1. Browser `POST /api/v1/applications` → creates row with status `INITIALIZED`
2. Browser `POST /api/v1/applications/{id}/upload-documents` → saves files to storage
3. Browser `POST /api/v1/applications/{id}/start-analysis` → returns `202`, spawns background task
4. Background task runs the LangGraph `initial_graph` → stages update in Postgres
5. Browser polls `GET /api/v1/applications/{id}` every 3s → reads `status` + `analysis_progress_stage`
6. Browser polls `GET /api/v1/applications/{id}/agent-steps` every 2s → renders timeline
7. On completion, `DecisionVersion` row is created; status transitions to `SCORED`
8. Officer approves via `POST /api/v1/applications/{id}/versions/{n}/approve`

---

## 3. Repository Structure

```
CredAxis/
├── docker-compose.yml          # Postgres + Redis + backend services
├── pyproject.toml
├── backend/
│   ├── main.py                 # FastAPI app factory
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── alembic/                # Database migrations
│   │   └── versions/
│   │       ├── 001_initial.py
│   │       └── 002_add_application_fields.py
│   ├── api/
│   │   ├── router.py
│   │   └── endpoints/
│   │       ├── applications.py # All application routes
│   │       └── health.py
│   ├── agentic/
│   │   ├── graph.py            # LangGraph graph definitions
│   │   ├── state.py            # CreditAppState Pydantic model
│   │   ├── executor.py         # AgentExecutor singleton
│   │   ├── contracts.py        # AgentExecutionResult TypedDict
│   │   └── nodes/
│   │       ├── document_detection.py
│   │       ├── extraction.py
│   │       ├── validation.py
│   │       ├── research.py
│   │       ├── qualitative.py
│   │       ├── feature_engineering.py
│   │       ├── risk_engine_node.py
│   │       ├── cam_generation.py
│   │       ├── control_interpreter.py
│   │       └── resume_node.py
│   ├── core/
│   │   ├── config.py           # Settings (env vars)
│   │   ├── database.py         # SQLAlchemy async engine + session
│   │   └── redis_client.py     # Redis client + lock + cache helpers
│   ├── crud/                   # DB CRUD functions
│   ├── models/                 # SQLAlchemy ORM models
│   ├── schemas/                # Pydantic request/response schemas
│   ├── services/               # Business logic layer
│   │   ├── application_service.py
│   │   ├── chat_service.py
│   │   ├── hitl_service.py
│   │   └── version_service.py
│   ├── risk_engine/
│   │   ├── scoring_model.py    # calculate_risk() — public API
│   │   ├── feature_config.py   # Per-feature normalization functions
│   │   ├── feature_weights.py  # Weight map (must sum to 1.0)
│   │   ├── validators.py
│   │   ├── explainability.py
│   │   └── simulation.py
│   ├── storage/                # Storage backend abstraction
│   └── utils/
│       ├── logger.py
│       └── audit_logger.py
└── frontend/
    ├── app/
    │   ├── layout.tsx           # Root layout
    │   ├── page.tsx             # Landing / redirect
    │   ├── globals.css
    │   └── applications/
    │       ├── page.tsx         # Dashboard (list view)
    │       ├── new/
    │       │   └── page.tsx     # New application form
    │       └── [id]/
    │           └── page.tsx     # Agent timeline single-page view
    ├── components/
    │   ├── applications/        # ApplicationStatusBadge, GradeBadge, etc.
    │   └── layout/
    ├── lib/
    │   ├── api.ts               # All fetch calls (typed)
    │   ├── colors.ts            # Status/grade color helpers
    │   ├── formatters.ts        # Currency, date, score formatters
    │   ├── queryClient.tsx      # TanStack Query provider
    │   └── utils.ts             # clsx/cn helper
    └── types/
        └── index.ts             # All shared TypeScript types
```

---

## 4. Backend

### 4.1 Stack & Dependencies

| Package | Version | Purpose |
|---|---|---|
| `fastapi` | 0.115.5 | REST framework |
| `uvicorn[standard]` | 0.32.1 | ASGI server |
| `sqlalchemy` | 2.0.36 | ORM (async) |
| `asyncpg` | 0.30.0 | Async PostgreSQL driver |
| `alembic` | 1.14.0 | DB migrations |
| `redis` | 5.2.1 | State caching + distributed locks |
| `langgraph` | 0.2.52 | Multi-step agentic graph orchestration |
| `langchain-core` | 0.3.25 | LangChain primitives |
| `google-generativeai` | 0.8.3 | Gemini LLM (used in LLM nodes) |
| `PyMuPDF` | 1.24.14 | PDF text extraction |
| `pytesseract` | 0.3.13 | OCR for scanned documents |
| `numpy` / `pandas` / `scikit-learn` | latest stable | Numerical processing |
| `pydantic` | 2.10.3 | Data validation |

### 4.2 Configuration

All configuration is in `backend/core/config.py` via a `Settings` class loaded from environment variables (falls back to sensible defaults).

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://credaxis:credaxis@localhost:5432/credaxis` | Async Postgres connection string |
| `DATABASE_POOL_SIZE` | `10` | SQLAlchemy pool size |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection string |
| `REDIS_LOCK_TIMEOUT` | `60` | Application lock TTL in seconds |
| `STORAGE_PROVIDER` | `local` | `local` or `s3` |
| `LOCAL_STORAGE_PATH` | `backend/storage_data` | Root path for local document storage |
| `GEMINI_API_KEY` | _(required for LLM nodes)_ | Google Gemini API key |
| `GEMINI_MODEL` | `gemini-1.5-pro` | Gemini model name |
| `BASE_INTEREST_RATE` | `9.0` | Base lending rate (%) |
| `RISK_PREMIUM_MULTIPLIER` | `6.0` | Multiplier: `interest_rate = BASE + score × MULTIPLIER` |
| `LIMIT_MULTIPLIER_LOW` | `1.0` | Approved limit fraction for LOW grade |
| `LIMIT_MULTIPLIER_MEDIUM` | `0.8` | Approved limit fraction for MEDIUM grade |
| `LIMIT_MULTIPLIER_HIGH` | `0.5` | Approved limit fraction for HIGH grade |
| `OCR_CONFIDENCE_THRESHOLD` | `0.75` | Triggers HITL if OCR confidence is below this |
| `DEFAULT_REQUESTED_LIMIT` | `30_000_000` | Fallback loan amount (₹) if none provided |
| `APP_ENV` | `development` | `development` or `production` |
| `LOG_LEVEL` | `INFO` | Python logging level |

### 4.3 Database Models

#### `Application`

Primary entity representing a corporate loan application.

| Column | Type | Description |
|---|---|---|
| `application_id` | UUID (PK) | Auto-generated primary key |
| `company_name` | String(255) | Borrower company name |
| `created_by` | String(255) | Loan officer identifier |
| `pan_number` | String(20) | PAN card number (optional) |
| `contact_email` | String(255) | Primary contact email (optional) |
| `requested_loan_amount` | Float | Requested loan amount in ₹ |
| `loan_purpose` | String(500) | Purpose of the loan |
| `document_paths` | JSON | List of uploaded file paths |
| `status` | Enum `ApplicationStatus` | Current lifecycle status |
| `active_version` | Integer | Version number of the active decision |
| `thread_id` | String(36) | LangGraph thread ID (= `application_id`) |
| `hitl_reason` | Text | Reason string when `AWAITING_HITL` |
| `analysis_progress_stage` | Enum `AnalysisProgressStage` | Current stage in the pipeline |
| `created_at` / `updated_at` | DateTime(tz) | Timestamps |

**`ApplicationStatus` values:**

```
INITIALIZED → PROCESSING → SCORED
                         → AWAITING_HITL → PROCESSING (resumed)
                         → FAILED
SCORED → UNDER_REVIEW → APPROVED
                      → REJECTED
```

**`AnalysisProgressStage` values:**

`DOCUMENT_DETECTION → EXTRACTION → VALIDATION → RESEARCH → QUALITATIVE → FEATURE_ENGINEERING → SCORING → CAM_GENERATION → COMPLETE | FAILED`

---

#### `DecisionVersion`

Immutable record of one scored version of an application. Created after every completed analysis run (initial or control-mode).

| Column | Type | Description |
|---|---|---|
| `version_id` | UUID (PK) | |
| `application_id` | UUID (FK) | Parent application |
| `version_number` | Integer | Monotonically increasing (1, 2, 3…) |
| `parent_version` | Integer | Version this was derived from (for control-mode) |
| `risk_score` | Float | `[0, 1]` — higher = riskier |
| `interest_rate` | Float | Computed lending rate (%) |
| `approved_limit` | Float | Approved loan ceiling (₹) |
| `risk_grade` | String | `LOW` / `MEDIUM` / `HIGH` |
| `feature_snapshot` | JSON | Feature values that produced this score |
| `full_risk_output` | JSON | Complete output from `calculate_risk()` |
| `modified_features` | JSON | Features overridden in control mode |
| `weight_config_snapshot` | JSON | Weight config at time of scoring |
| `status` | Enum `VersionStatus` | `PENDING` / `APPROVED` / `REJECTED` |
| `created_by` | String | `"system"` or `"officer_chat"` |
| `created_at` | DateTime(tz) | |

---

#### `AgentStepLog`

One row per agent node execution. Powers the timeline UI.

| Column | Type | Description |
|---|---|---|
| `step_id` | UUID (PK) | |
| `application_id` | UUID (FK) | |
| `version_number` | Integer | Which pipeline run this belongs to |
| `agent_name` | String(100) | Node name (e.g. `"document_detection_node"`) |
| `input_snapshot` | JSON | State snapshot passed to the node |
| `output_snapshot` | JSON | State snapshot returned from the node |
| `confidence_score` | Float | `[0, 1]` — node-level confidence |
| `requires_human` | Boolean | Whether this step triggered HITL |
| `execution_time_ms` | Integer | Wall time for node execution |
| `error_message` | String(2000) | Error text if the node threw |
| `created_at` | DateTime(tz) | |

---

#### `ChatMessage`

Officer ↔ system messages for a single application.

| Column | Type | Description |
|---|---|---|
| `message_id` | UUID (PK) | |
| `application_id` | UUID (FK) | |
| `role` | Enum `ChatRole` | `officer` or `system` |
| `content` | Text | Message body |
| `created_at` | DateTime(tz) | |

---

#### `RiskFeature`

Denormalized per-feature row for analytics and audit. Mirrors `feature_snapshot` on the version but queryable by feature name.

---

### 4.4 Database Migrations

Alembic is used for schema migrations.

| Revision | Description |
|---|---|
| `001_initial` | Initial schema: all base tables |
| `002_add_application_fields` | Adds `pan_number`, `contact_email`, `requested_loan_amount`, `loan_purpose`, `document_paths`; adds `QUALITATIVE` enum value |

**Common commands:**

```bash
cd backend

# Show current revision
alembic current

# Apply all migrations
alembic upgrade head

# Rollback one step
alembic downgrade -1

# Generate a new migration (autogenerate from model changes)
alembic revision --autogenerate -m "description"
```

> **Note:** `DROP VALUE` is not supported in PostgreSQL for enum types. Downgrading `002` does not remove the `QUALITATIVE` enum value.

---

### 4.5 API Endpoints

Base path: `/api/v1`

#### Health

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Liveness check |

#### Applications

| Method | Path | Body | Response | Description |
|---|---|---|---|---|
| `POST` | `/applications` | `ApplicationCreate` | `ApplicationResponse` | Create application |
| `GET` | `/applications` | — | `ApplicationResponse[]` | List all (pagination: `skip`, `limit`) |
| `GET` | `/applications/{id}` | — | `ApplicationResponse` | Get single application |
| `POST` | `/applications/{id}/upload-documents` | `multipart/form-data` `files[]` | `{ uploaded_count, paths }` | Upload documents |
| `POST` | `/applications/{id}/start-analysis` | — | `202 { message }` | Kick off agentic pipeline |
| `GET` | `/applications/{id}/agent-steps` | — | `AgentStepLogResponse[]` | Timeline steps |
| `GET` | `/applications/{id}/versions` | — | `DecisionVersionResponse[]` | All versions |
| `POST` | `/applications/{id}/versions/{n}/approve` | — | `VersionActionResponse` | Approve version `n` |
| `POST` | `/applications/{id}/versions/{n}/reject` | — | `VersionActionResponse` | Reject version `n` |
| `GET` | `/applications/{id}/chat` | — | `ChatMessageResponse[]` | Chat history |
| `POST` | `/applications/{id}/chat` | `{ message: string }` | `{ new_version, messages }` | Send control message |
| `POST` | `/applications/{id}/resume` | `{ [feature]: value }` | `DecisionVersionResponse` | Resume after HITL |
| `GET` | `/applications/{id}/state` | — | `{ cached_state }` | Debug: Redis thread state |

**Interactive API docs:** `http://localhost:8000/docs` (Swagger UI), `http://localhost:8000/redoc` (ReDoc)

#### `ApplicationCreate` schema

```json
{
  "company_name": "Acme Industries Pvt. Ltd.",
  "created_by": "officer@credaxis.com",
  "pan_number": "ABCDE1234F",
  "contact_email": "cfo@acmeindustries.com",
  "requested_loan_amount": 50000000,
  "loan_purpose": "Working capital expansion"
}
```

---

### 4.6 Service Layer

Services are the only layer allowed to call the agentic executor. No endpoint may call `agent_executor` directly.

| Service | Key functions |
|---|---|
| `application_service` | `service_create_application`, `service_start_analysis`, `service_get_application`, `service_list_applications`, `_run_initial_analysis` (background task) |
| `version_service` | `service_list_versions`, `service_approve_version`, `service_reject_version`, `service_run_control_mode` |
| `hitl_service` | `service_resume_hitl` — validates AWAITING_HITL state, calls `agent_executor.resume()`, persists new version |
| `chat_service` | `service_send_chat` — persists officer message, calls `service_run_control_mode`, persists system reply |

**Idempotency guard in `service_start_analysis`:**

Only `INITIALIZED` or `FAILED` applications may transition to `PROCESSING`. Any other status returns HTTP 409. The status is updated to `PROCESSING` _before_ the background task is added, so concurrent requests are safely rejected.

**Application lock (`application_lock`):**

A Redis-based async context manager (`aioredis`). Acquired around any background task or HITL resume to prevent concurrent modifications to the same application.

```python
async with application_lock(str(application_id)):
    # safe to run agent
```

---

### 4.7 CRUD Layer

Pure database functions, no business logic.

| Module | Functions |
|---|---|
| `application_crud` | `create_application`, `get_application`, `get_application_or_404`, `list_applications`, `update_application_status` |
| `version_crud` | `create_version`, `get_next_version_number`, `get_version`, `update_version_status` |
| `agent_step_crud` | `create_step_log`, `list_step_logs` |
| `chat_crud` | `create_chat_message`, `create_system_message`, `list_chat_messages` |
| `risk_feature_crud` | `bulk_create_risk_features` |

---

## 5. Agentic Pipeline (LangGraph)

### 5.1 Graphs

Three separate `StateGraph[CreditAppState]` graphs are defined in `agentic/graph.py`:

#### Graph 1 — `initial_graph`

Full analysis pipeline, triggered once per application.

```
document_detection_node
        │
        ▼
   extraction_node
        │
   [HITL check] ──── requires_human=True ──→ END (AWAITING_HITL)
        │
   validation_node
        │
    research_node
        │
  qualitative_node
        │
feature_engineering_node
        │
   [HITL check] ──── requires_human=True ──→ END (AWAITING_HITL)
        │
  risk_engine_node
        │
  cam_generation_node
        │
       END
```

#### Graph 2 — `control_graph`

Triggered by officer chat. Interprets the instruction and re-scores.

```
control_interpreter_node
        │
   [no-op check] ─── no modification ──→ END
        │
feature_engineering_node
        │
  risk_engine_node
        │
       END
```

#### Graph 3 — `resume_graph`

Resumes after a HITL interrupt with human-supplied corrections.

```
resume_node (applies corrections to state)
        │
feature_engineering_node
        │
  risk_engine_node
        │
  cam_generation_node
        │
       END
```

---

### 5.2 State Object

`CreditAppState` (Pydantic `BaseModel`) is the single source of truth threaded through every node. It is fully JSON-serializable and stored in Redis via LangGraph's checkpointer.

```python
class CreditAppState(BaseModel):
    application_id: str

    # Inputs
    raw_documents: list[str]          # File paths

    # Extracted data (filled by extraction_node)
    extracted_data: dict[str, Any]
    structured_features: dict[str, Any]   # Feature vector for risk engine
    external_intel: dict[str, Any]
    qualitative_signals: dict[str, Any]

    # Outputs
    risk_output: dict[str, Any]       # From calculate_risk()
    cam_summary: dict[str, Any]       # From cam_generation_node

    # Versioning
    version_number: Optional[int]

    # Control mode
    modification_object: Optional[dict[str, Any]]

    # Misc
    flags: dict[str, Any]             # doc_type, anomaly_flags, etc.

    # HITL
    requires_human: bool
    human_reason: Optional[str]

    # Progress
    current_node: Optional[str]
    execution_log: list[str]
```

**Key method:** `to_output_contract()` — returns the dict that the backend service reads after graph completion:

```python
{
    "requires_human": bool,
    "human_reason": str | None,
    "risk_output": { ... },
    "structured_features": { ... },
    "external_intel": { ... },
    "flags": { ... },
    "cam_summary": { ... },
}
```

---

### 5.3 Node Reference

| Node | File | Role | LLM? |
|---|---|---|---|
| `document_detection_node` | `nodes/document_detection.py` | Classify documents as `digital` or `scanned` by filename heuristics | No |
| `extraction_node` | `nodes/extraction.py` | Extract text + financial figures from documents (PyMuPDF / Tesseract OCR) | Yes (Gemini: structure extracted text) |
| `validation_node` | `nodes/validation.py` | Cross-validate extracted figures; flag anomalies | No |
| `research_node` | `nodes/research.py` | Fetch external signals (litigation, GST, regulatory flags) | Yes (Gemini) |
| `qualitative_node` | `nodes/qualitative.py` | Generate qualitative credit signals from document content | Yes (Gemini) |
| `feature_engineering_node` | `nodes/feature_engineering.py` | Map raw financials → normalized feature vector `structured_features` | No |
| `risk_engine_node` | `nodes/risk_engine_node.py` | Call `calculate_risk(structured_features)` → `risk_output` | No (pure deterministic) |
| `cam_generation_node` | `nodes/cam_generation.py` | Write Credit Appraisal Memorandum: executive summary, strengths, risks, recommendations | Yes (Gemini) |
| `control_interpreter_node` | `nodes/control_interpreter.py` | Parse officer instruction into structured `modification_object` | Yes (Gemini) |
| `resume_node` | `nodes/resume_node.py` | Apply human corrections from `correction_payload` to `structured_features` | No |

**HITL triggers (checked after `extraction_node` and `feature_engineering_node`):**

- OCR confidence below `OCR_CONFIDENCE_THRESHOLD` (default 0.75)
- Any feature value is missing or implausible
- Anomaly flags raised by `validation_node`

When `requires_human = True`, the graph terminates early at the conditional edge and application status moves to `AWAITING_HITL`.

---

### 5.4 HITL Interrupt Mechanism

```
1. Agent sets state.requires_human = True, state.human_reason = "..."
2. Conditional edge routes to END
3. Backend sets application.status = AWAITING_HITL
4. Frontend polls, sees AWAITING_HITL, shows HITLPanel inline
5. Officer fills in corrected feature values and submits
6. POST /applications/{id}/resume with correction_payload:
     { "debt_to_equity": 1.2, "interest_coverage_ratio": 3.5, ... }
7. hitl_service calls agent_executor.resume(id, correction_payload)
8. resume_graph:  resume_node → feature_engineering → risk_engine → cam_generation
9. New DecisionVersion created; status → SCORED
```

The LangGraph Redis checkpointer persists the thread state between the interrupt and resume, so all prior extracted data is retained.

---

### 5.5 AgentExecutor

`agentic/executor.py` — singleton that wraps all graph invocations. The backend service layer is the only caller.

```python
agent_executor.run_initial(application_id)       # initial_graph
agent_executor.run_control(application_id, mod)  # control_graph
agent_executor.resume(application_id, payload)   # resume_graph
```

**Checkpointer fallback chain:**

1. `langgraph.checkpoint.redis.RedisSaver` — preferred (persists across restarts)
2. `langgraph.checkpoint.memory.MemorySaver` — in-memory fallback
3. No checkpointer — graph runs stateless

All graphs are compiled lazily on first call. The `thread_id` matches `application_id`, ensuring each application has its own independent LangGraph thread.

Graph invocation is run in a `ThreadPoolExecutor` via `asyncio.run_in_executor` so it doesn't block the async event loop.

---

## 6. Risk Engine

The risk engine is a fully deterministic, LLM-free Python module. Located in `backend/risk_engine/`.

### 6.1 Scoring Model

Entry point: `risk_engine.scoring_model.calculate_risk(features, config, requested_limit)`

**Algorithm:**

```
1. Validate feature keys against FEATURE_WEIGHTS
2. Normalize each feature to [0, 1] using feature-specific functions (feature_config.py)
3. risk_score = Σ (normalized_feature_i × weight_i)      # weighted sum, range [0, 1]
4. grade = LOW if score ≤ 0.30 else MEDIUM if ≤ 0.60 else HIGH
5. interest_rate = BASE_INTEREST_RATE + risk_score × RISK_PREMIUM_MULTIPLIER
6. approved_limit = requested_limit × LIMIT_MULTIPLIER[grade]
7. feature_contributions = { feature: normalized_value × weight }
```

**Grade thresholds:**

| Score range | Grade |
|---|---|
| `[0.00, 0.30]` | LOW (green) |
| `(0.30, 0.60]` | MEDIUM (amber) |
| `(0.60, 1.00]` | HIGH (red) |

**Interest rate formula:**

```
interest_rate (%) = 9.0 + risk_score × 6.0
```

For example, `risk_score = 0.335` → `interest_rate = 9.0 + 0.335 × 6.0 = 11.01%`

**Approved limit formula:**

```
approved_limit = requested_limit × multiplier
  LOW:    × 1.0  (full amount)
  MEDIUM: × 0.8  (80%)
  HIGH:   × 0.5  (50%)
```

Optional `config` parameter lets callers override weights, base rate, and limit multipliers on a per-call basis (used by control mode).

---

### 6.2 Feature Weights

Defined in `risk_engine/feature_weights.py`. Must sum to exactly 1.0 (validated at import time).

| Feature | Weight | Direction |
|---|---|---|
| `debt_to_equity` | 0.15 | Higher = riskier |
| `interest_coverage_ratio` | 0.15 | Higher = safer (inverted) |
| `litigation_count` | 0.10 | Higher = riskier |
| `gst_bank_mismatch_percent` | 0.15 | Higher = riskier |
| `capacity_utilization` | 0.10 | Context-dependent |
| `promoter_risk_score` | 0.10 | Higher = riskier |
| `regulatory_risk_score` | 0.10 | Higher = riskier |
| `cash_flow_volatility` | 0.15 | Higher = riskier |

---

### 6.3 Feature Normalization

Each feature is normalized to `[0, 1]` by a dedicated function in `feature_config.py`:

| Feature | Normalization |
|---|---|
| `debt_to_equity` | Stepped: ≤0.5→0.1, ≤1.0→0.3, ≤2.0→0.6, else→0.9 |
| `interest_coverage_ratio` | Inverted stepped: ≥5.0→0.1, ≥3.0→0.3, ≥1.5→0.6, else→0.9 |
| `litigation_count` | Stepped: 0→0.1, ≤5→0.3, ≤15→0.6, else→0.9 |
| `gst_bank_mismatch_percent` | Stepped: ≤5%→0.1, ≤15%→0.4, ≤30%→0.7, else→0.95 |
| (others) | Defined in `feature_config.py` |

---

### 6.4 Output Format

`calculate_risk()` returns:

```json
{
  "risk_score": 0.334995,
  "grade": "MEDIUM",
  "interest_rate": 11.01,
  "approved_limit": 24000000.0,
  "feature_contributions": {
    "debt_to_equity": 0.045,
    "interest_coverage_ratio": 0.015,
    "gst_bank_mismatch_percent": 0.015,
    ...
  },
  "normalized_features": {
    "debt_to_equity": 0.3,
    "interest_coverage_ratio": 0.1,
    ...
  }
}
```

**Important:** `interest_rate` is already a percentage value (e.g. `11.01`, not `0.1101`). The frontend must not multiply it by 100.

---

## 7. Storage

`backend/storage/` provides an abstracted storage backend.

- **Local storage** (default): Files are saved under `{LOCAL_STORAGE_PATH}/{application_id}/documents/{filename}`
- **S3** (configurable): Set `STORAGE_PROVIDER=s3` and relevant AWS credentials

Accepted file types: PDF, PNG, JPEG, WEBP, XLSX, XLS, CSV  
Max file size: 50 MB per file

Upload endpoint: `POST /api/v1/applications/{id}/upload-documents` (multipart/form-data, field name `files`)

Stored paths are saved as a JSON array in `applications.document_paths` and passed as `raw_documents` to the agent's initial state.

---

## 8. Frontend

### 8.1 Stack & Dependencies

| Package | Version | Purpose |
|---|---|---|
| `next` | 16.1.6 | React framework (App Router + Turbopack) |
| `react` | 19.2.3 | UI framework |
| `@tanstack/react-query` | ^5.90 | Server state + polling |
| `react-hook-form` | ^7.71 | Form state management |
| `zod` | ^4.3 | Schema validation |
| `sonner` | ^2.0 | Toast notifications |
| `lucide-react` | ^0.576 | Icons |
| `recharts` | ^3.7 | Charts (risk score visualization) |
| `tailwindcss` | — | Utility CSS |
| `shadcn/ui` + Radix UI | — | Accessible component primitives |
| `date-fns` | ^4.1 | Date formatting |

### 8.2 Pages & Routing

| Route | File | Description |
|---|---|---|
| `/` | `app/page.tsx` | Landing — redirects to `/applications` |
| `/applications` | `app/applications/page.tsx` | Dashboard: list of all applications with status, stage, company, amount |
| `/applications/new` | `app/applications/new/page.tsx` | Create application with drag-and-drop file upload |
| `/applications/[id]` | `app/applications/[id]/page.tsx` | Full single-page agent timeline experience |

### 8.3 API Client

`frontend/lib/api.ts` — all backend calls are centralized here. Uses a typed `apiFetch<T>` wrapper.

```typescript
const BASE_URL = process.env.NEXT_PUBLIC_API_URL + "/api/v1";
```

| Function | Method | Endpoint |
|---|---|---|
| `listApplications(params?)` | GET | `/applications` |
| `createApplication(data)` | POST | `/applications` |
| `getApplication(id)` | GET | `/applications/{id}` |
| `uploadDocuments(id, files[])` | POST multipart | `/applications/{id}/upload-documents` |
| `startAnalysis(id)` | POST | `/applications/{id}/start-analysis` |
| `getStepLogs(id)` | GET | `/applications/{id}/agent-steps` |
| `getVersions(id)` | GET | `/applications/{id}/versions` |
| `approveVersion(appId, n)` | POST | `/applications/{appId}/versions/{n}/approve` |
| `rejectVersion(appId, n)` | POST | `/applications/{appId}/versions/{n}/reject` |
| `getChatHistory(id)` | GET | `/applications/{id}/chat` |
| `sendChatMessage(id, msg)` | POST | `/applications/{id}/chat` |
| `resumeHITL(id, payload)` | POST | `/applications/{id}/resume` |

### 8.4 Type Definitions

`frontend/types/index.ts`

```typescript
type ApplicationStatus = "INITIALIZED" | "PROCESSING" | "AWAITING_HITL" |
  "SCORED" | "UNDER_REVIEW" | "APPROVED" | "REJECTED" | "FAILED";

type ProgressStage = "DOCUMENT_DETECTION" | "EXTRACTION" | "VALIDATION" |
  "RESEARCH" | "QUALITATIVE" | "FEATURE_ENGINEERING" | "SCORING" |
  "CAM_GENERATION" | "COMPLETE" | "FAILED" | null;

type Application = {
  application_id: string;      // UUID
  company_name: string;
  created_by: string;
  pan_number: string | null;
  contact_email: string | null;
  requested_loan_amount: number | null;
  loan_purpose: string | null;
  document_paths: string[] | null;
  status: ApplicationStatus;
  active_version: number | null;
  thread_id: string;
  analysis_progress_stage: ProgressStage;
  hitl_reason: string | null;
  created_at: string;
  updated_at: string;
};

type StepLog = {
  step_id: string;
  application_id: string;
  version_number: number | null;
  agent_name: string;
  output_snapshot: Record<string, unknown> | null;
  confidence_score: number | null;     // [0, 1]
  requires_human: boolean;
  execution_time_ms: number | null;
  error_message: string | null;
  created_at: string;
};

type DecisionVersion = {
  version_id: string;
  version_number: number;
  parent_version: number | null;
  risk_score: number | null;           // [0, 1]
  interest_rate: number | null;        // Already a percentage (e.g. 11.01)
  approved_limit: number | null;       // ₹ absolute value
  risk_grade: string | null;           // "LOW" | "MEDIUM" | "HIGH"
  feature_snapshot: Record<string, unknown> | null;
  full_risk_output: Record<string, unknown> | null;
  status: "PENDING" | "APPROVED" | "REJECTED";
  created_by: string;
  created_at: string;
};
```

### 8.5 Component Library

Located in `frontend/components/`:

| Component | Description |
|---|---|
| `ApplicationStatusBadge` | Colored pill for `ApplicationStatus` values |
| `GradeBadge` | Colored pill for `LOW` / `MEDIUM` / `HIGH` grades |

**Color system** (`frontend/lib/colors.ts`):

```typescript
gradeColor("LOW")    // "#16a34a"  green
gradeColor("MEDIUM") // "#d97706"  amber
gradeColor("HIGH")   // "#dc2626"  red

gradeBg("LOW")       // "#dcfce7"
gradeBg("MEDIUM")    // "#fef3c7"
gradeBg("HIGH")      // "#fee2e2"
```

**Formatters** (`frontend/lib/formatters.ts`):

| Function | Example |
|---|---|
| `formatINR(24000000, true)` | `"₹2.40 Cr"` |
| `formatINR(500000, false)` | `"₹5,00,000"` |
| `formatScore(0.335)` | `"33.5%"` |
| `relativeTime("2026-03-05T10:00:00Z")` | `"3 minutes ago"` |
| `formatNodeName("document_detection_node")` | `"Document Detection"` |
| `featureLabel("debt_to_equity")` | `"Debt To Equity"` |

### 8.6 Agent Timeline Page

`frontend/app/applications/[id]/page.tsx` — the main page. A single-page experience rendering the full application lifecycle.

**Polling intervals:**

| Query | Interval | Condition |
|---|---|---|
| `getApplication` | 3s | status is `PROCESSING` or `AWAITING_HITL` |
| `getStepLogs` | 2s | same |
| `getVersions` | 5s | same |
| `getChatHistory` | 5s | status is `SCORING`, `APPROVED`, or `UNDER_REVIEW` |

**Sections rendered per status:**

| Status | What's shown |
|---|---|
| `INITIALIZED` | Header + "Start Analysis" button |
| `PROCESSING` | Spinner banner + live-updating agent timeline |
| `AWAITING_HITL` | Agent timeline + inline HITL correction panel |
| `SCORED` / `UNDER_REVIEW` | Timeline + version result cards + chat |
| `APPROVED` / `REJECTED` | Same as above, with final status badge |
| `FAILED` | Error banner |

**`StepCard` component:**

- Left colored border: green (success), amber (HITL), red (error)
- Agent name formatted from snake_case
- Confidence bar (progress bar, color-coded)
- Execution time badge
- `OutputViewer` — collapsible, renders structured output (not raw JSON):
  - `confidence_*` fields → progress bars
  - `doc_type` → filename chips with document type badges
  - `cam_summary` → executive summary block + strength/risk bullet lists
  - `feature_contributions` → sorted bar chart per feature
  - Boolean fields → green/red pills
  - String lists → colored bullet lists

**`VersionResultCard` component:**

- Risk score (× 100 to show as %)
- Grade badge (LOW/MEDIUM/HIGH with color)
- Interest rate (`> 1` → display as-is, else `× 100`)
- Approved limit (formatted in Cr/Lac)
- Feature snapshot (expandable grid)
- Approve / Reject buttons (only for `PENDING` versions)

**`HITLPanel` component:**

Shown when `status === "AWAITING_HITL"`. Auto-populates fields from `latestVersion.feature_snapshot`. Officer edits numeric values and clicks "Submit Corrections & Resume" or "Approve As-Is".

Calls: `resumeHITL(id, { feature_key: value, ... })`

**`ChatSection` component:**

Available when status is `SCORED`, `UNDER_REVIEW`, or `APPROVED`. Officer messages appear right-aligned (brown), system messages left-aligned (cream). Sending a message triggers `control_graph` → creates a new version.

---

## 9. Application Lifecycle

Complete end-to-end flow:

```
[Loan Officer opens browser]

1. POST /applications
   → status: INITIALIZED

2. POST /applications/{id}/upload-documents
   → document_paths saved

3. POST /applications/{id}/start-analysis
   → status: PROCESSING, stage: DOCUMENT_DETECTION
   → background task: _run_initial_analysis()

   ┌── Agent pipeline runs ─────────────────────────────────────────┐
   │  Each node:                                                     │
   │  - Updates analysis_progress_stage on Application              │
   │  - Creates AgentStepLog row with output_snapshot               │
   │                                                                 │
   │  document_detection → extraction                                │
   │    [HITL check] → if triggered:                                 │
   │       status: AWAITING_HITL                                     │
   │       Officer reviews, submits corrections                      │
   │       POST /resume → resume_graph continues                     │
   │    else:                                                        │
   │       validation → research → qualitative → feature_engineering │
   │       [HITL check] → same pattern                               │
   │       risk_engine → cam_generation                              │
   └─────────────────────────────────────────────────────────────────┘

4. Pipeline complete:
   → DecisionVersion v1 created (status: PENDING)
   → Application: status=SCORED, active_version=1, stage=COMPLETE

5. Officer reviews version card:
   - risk_score, grade, interest_rate, approved_limit visible
   - Feature snapshot expandable

6a. Officer approves:
    POST /applications/{id}/versions/1/approve
    → version.status = APPROVED
    → application.status = APPROVED

6b. Officer rejects:
    POST /applications/{id}/versions/1/reject
    → version.status = REJECTED
    → application.status = UNDER_REVIEW

7. Officer sends chat instruction:
   "Increase interest coverage ratio assumption to 4.0 and re-score"
   → POST /applications/{id}/chat
   → control_graph runs
   → DecisionVersion v2 created
   → System message: "v2 created. Score: X, Grade: Y"
```

---

## 10. Running Locally

### Prerequisites

- Python 3.11+
- Node.js 20+
- PostgreSQL 14+ running locally (or via Docker)
- Redis 7+ running locally (or via Docker)
- Tesseract OCR installed (for scanned document extraction)
- Gemini API key (required for LLM nodes)

### Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux/macOS

# Install dependencies
pip install -r requirements.txt

# Copy and fill environment variables
copy .env.example .env         # Windows
# cp .env.example .env         # Linux/macOS
# Edit .env: set DATABASE_URL, REDIS_URL, GEMINI_API_KEY

# Run migrations
alembic upgrade head

# Start server
uvicorn main:app --reload --port 8000
```

Backend available at: `http://localhost:8000`  
API docs: `http://localhost:8000/docs`

### Frontend

```bash
cd frontend

# Install dependencies
npm install

# Create environment file
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local

# Start dev server (Turbopack)
npm run dev
```

Frontend available at: `http://localhost:3000`

### Infrastructure (quickstart with Docker)

```bash
# From repo root — start Postgres and Redis only
docker compose up postgres redis -d
```

---

## 11. Docker Deployment

The `docker-compose.yml` at the repo root defines three services: `backend`, `postgres`, and `redis`.

```bash
# Build and start all services
docker compose up --build

# Or detached
docker compose up --build -d

# View logs
docker compose logs -f backend

# Stop everything
docker compose down
```

**Ports exposed:**

| Service | Port |
|---|---|
| Backend | `8000` |
| PostgreSQL | `5432` |
| Redis | `6379` |

**Persistent volumes:**

| Volume | Content |
|---|---|
| `postgres_data` | PostgreSQL data directory |
| `credaxis_storage` | Uploaded documents (`/app/storage_data`) |

**Health checks:** Both Postgres and Redis have Docker health checks defined. The backend service will not start until both are healthy.

**⚠️ After first deploy, run migrations:**

```bash
docker compose exec backend alembic upgrade head
```

---

## 12. Environment Variables Reference

Full list of `.env` variables accepted by the backend:

```env
# Database
DATABASE_URL=postgresql+asyncpg://credaxis:credaxis@localhost:5432/credaxis
DATABASE_POOL_SIZE=10
DATABASE_MAX_OVERFLOW=20

# Redis
REDIS_URL=redis://localhost:6379/0
REDIS_LOCK_TIMEOUT=60

# Storage
STORAGE_PROVIDER=local
LOCAL_STORAGE_PATH=./storage_data

# LLM
GEMINI_API_KEY=your-gemini-key-here
GEMINI_MODEL=gemini-1.5-pro

# Risk Engine
BASE_INTEREST_RATE=9.0
RISK_PREMIUM_MULTIPLIER=6.0
LIMIT_MULTIPLIER_LOW=1.0
LIMIT_MULTIPLIER_MEDIUM=0.8
LIMIT_MULTIPLIER_HIGH=0.5
OCR_CONFIDENCE_THRESHOLD=0.75
DEFAULT_REQUESTED_LIMIT=30000000.0

# LLM Retries
MAX_RETRY_LLM=2

# App
APP_ENV=development
DEBUG=true
LOG_LEVEL=INFO
```

Frontend `.env.local`:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

---

*Documentation generated March 2026. Reflects codebase state after migration 002.*
