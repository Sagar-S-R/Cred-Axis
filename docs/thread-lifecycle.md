# CredAxis — Thread Lifecycle

## Thread = Application

In CredAxis, the terms **thread** and **application** are interchangeable. Every `Application` has a `thread_id` equal to its `id` (UUID). This single identifier is the namespace for:

- The PostgreSQL row (`applications.id`)
- The Redis distributed lock key (`application_lock:{thread_id}`)
- The LangGraph checkpoint (`configurable.thread_id`)
- The Redis thread-state cache

---

## Application Status State Machine

```mermaid
stateDiagram-v2
    [*] --> INITIALIZED : POST /applications
    INITIALIZED --> PROCESSING : POST /start
    FAILED --> PROCESSING : POST /start (retry)
    PROCESSING --> AWAITING_HITL : Pipeline interrupted\n(low OCR confidence or\nfeature validation failure)
    PROCESSING --> SCORED : Pipeline complete
    PROCESSING --> FAILED : Unhandled exception
    SCORED --> UNDER_REVIEW : Officer opens review
    SCORED --> APPROVED : Version approved
    SCORED --> REJECTED : Version rejected
    AWAITING_HITL --> PROCESSING : POST /hitl/resume
    UNDER_REVIEW --> APPROVED : Version approved
    UNDER_REVIEW --> REJECTED : Version rejected
    UNDER_REVIEW --> SCORED : Officer runs control mode\n(new version created)
    APPROVED --> [*]
    REJECTED --> [*]
```

---

## State Transition Details

### `INITIALIZED → PROCESSING`

**Trigger:** `POST /api/v1/applications/{id}/start`

**What happens:**
1. Service checks status is `INITIALIZED` or `FAILED` (else 409)
2. Status set to `PROCESSING` **synchronously** (before background task starts)
3. Background task queued with FastAPI `BackgroundTasks`
4. HTTP 202 returned immediately

**Why synchronous status update?** Prevents a race where a second `POST /start` arrives before the background task begins and sees `INITIALIZED` — it would start a second analysis. By immediately setting `PROCESSING`, concurrent callers get 409.

---

### `PROCESSING → AWAITING_HITL`

**Trigger:** Any HITL condition inside the agentic graph:
- `extraction` node: `confidence < OCR_CONFIDENCE_THRESHOLD`
- `feature_engineering` node: `validate_features()` raises `ValueError`

**What happens:**
1. Graph exits early via conditional `_should_interrupt()` edge → `END`
2. `AgentExecutor` returns `result.requires_human = True` + `result.human_reason`
3. `application_service._run_initial_analysis()` sets status to `AWAITING_HITL`
4. Frontend polls `GET /status` and sees `AWAITING_HITL` + `human_reason`

---

### `AWAITING_HITL → PROCESSING → SCORED`

**Trigger:** `POST /api/v1/applications/{id}/hitl/resume`

**What happens:**
1. `hitl_service` validates status is `AWAITING_HITL` (else 400)
2. Acquires Redis lock
3. Calls `agent_executor.resume(application_id, correction_payload)`
4. Resume graph runs: `resume_node → feature_engineering → risk_engine → cam_generation`
5. New `DecisionVersion` created (version N+1, `parent_version = N`)
6. `active_version_id` updated
7. Status set to `SCORED`

---

### `PROCESSING → FAILED`

**Trigger:** Any unhandled exception in background analysis task.

**What happens:**
1. Exception is caught in `_run_initial_analysis()` try/except
2. Status set to `FAILED`
3. `AgentStepLog` entry created with `status="ERROR"` and `error_message`
4. Application can be retried via `POST /start` (re-triggers from `INITIALIZED`/`FAILED`)

---

### `SCORED → APPROVED` or `SCORED → REJECTED`

**Trigger:** `POST /api/v1/versions/{version_id}/approve` or `/reject`

**What happens:**
1. Redis lock acquired
2. Version `status` updated (`APPROVED` or `REJECTED`)
3. `applications.active_version_id` set to this version
4. Application `status` set to `APPROVED` or `REJECTED`
5. Audit log emitted

---

## Progress Tracking

While in `PROCESSING`, the frontend can poll `GET /applications/{id}/status` which returns `progress_stage`. The stage is updated by each node as it begins execution:

| Stage | Node | Typical Duration |
|---|---|---|
| `DOCUMENT_DETECTION` | document_detection | < 1s |
| `EXTRACTION` | extraction | 3–15s (OCR much longer) |
| `VALIDATION` | validation | < 1s |
| `RESEARCH` | research | 2–8s (Gemini) |
| `QUALITATIVE` | qualitative | < 1s |
| `FEATURE_ENGINEERING` | feature_engineering | < 1s |
| `RISK_SCORING` | risk_engine_node | < 1s |
| `CAM_GENERATION` | cam_generation | 3–10s (Gemini) |

Total typical duration: **10–35 seconds** (digital documents, fast network)

---

## Version Branching Over Lifecycle

A typical application lifecycle may produce multiple versions:

```
v1 (PENDING)   ← initial analysis
v2 (PENDING)   ← officer runs control mode via chat
v3 (PENDING)   ← HITL resume after low OCR confidence
v3 (APPROVED)  ← officer approves v3
                 active_version_id → v3
v1 (PENDING), v2 (PENDING) still exist for audit purposes
```

Versions are **never deleted**. The `parent_version` field links each derived version to its predecessor.
