# CredAxis — System Architecture

## Overview

CredAxis is a multi-layer, agentic credit decisioning platform for corporate loans. It combines a deterministic risk-scoring engine with an LLM-orchestrated document intelligence pipeline, all managed through a robust FastAPI backend with PostgreSQL persistence and Redis-based distributed locking.

---

## High-Level Architecture Diagram

```mermaid
graph TB
    subgraph Frontend ["Frontend (React)"]
        UI[Loan Officer Dashboard]
    end

    subgraph API ["FastAPI Backend — Port 8000"]
        EP[REST Endpoints<br/>/api/v1/applications/...]
        SVC[Service Layer]
        CRUD[CRUD Layer]
        LOCK[Redis Lock Manager<br/>application_lock()]
    end

    subgraph Agentic ["Agentic Execution Layer (LangGraph)"]
        EX[AgentExecutor Singleton]
        subgraph Graphs ["StateGraph(CreditAppState)"]
            IG[Initial Graph<br/>8 nodes]
            CG[Control Graph<br/>3 nodes]
            RG[Resume Graph<br/>4 nodes]
        end
    end

    subgraph Risk ["Risk Engine (Pure Python)"]
        SC[Scoring Model]
        NR[Normalizers]
        EX2[Explainability]
        SIM[Simulation]
    end

    subgraph Storage ["Persistence"]
        PG[(PostgreSQL 16<br/>5 tables)]
        RD[(Redis 7<br/>Locks + Cache)]
        FS[Local File Storage<br/>Documents + CAM PDFs]
    end

    subgraph LLM ["External Services"]
        GM[Gemini API<br/>Extraction · Research · CAM]
        OCR[Tesseract OCR<br/>PyMuPDF · pdf2image]
    end

    UI -->|HTTP| EP
    EP --> SVC
    SVC --> CRUD
    SVC --> LOCK
    SVC --> EX
    CRUD --> PG
    LOCK --> RD
    EX --> Graphs
    Graphs --> Risk
    Graphs --> OCR
    Graphs --> GM
    Graphs --> FS
    EX --> RD
```

---

## Layer Separation

| Layer | Responsibility | May Call |
|---|---|---|
| **API Endpoints** | HTTP contract: deserialize req, call service, serialize resp | Service layer only |
| **Service Layer** | Business logic, orchestration, acquire/release locks | CRUD, AgentExecutor, Redis |
| **CRUD Layer** | Single-table DB ops; no cross-entity logic | SQLAlchemy session |
| **Agentic Layer** | Document processing, LLM calls, graph execution | Risk Engine, Gemini, OCR, Storage |
| **Risk Engine** | Pure math: score, normalize, explain, simulate | Nothing (pure functions) |
| **Storage** | Abstract file I/O | Filesystem / Cloud |

---

## Thread Model

Every `Application` has a `thread_id` that equals its `application_id`. The thread ID is the Redis namespace for:
1. The distributed lock key: `application_lock:{application_id}`
2. The LangGraph checkpoint key (state persistence across graph runs)
3. The Redis thread-state cache key

This one-to-one mapping ensures that concurrent operations on the same application are serialized and any graph state can always be resumed.

---

## Concurrency & Locking

```mermaid
sequenceDiagram
    participant O1 as Officer A
    participant O2 as Officer B
    participant API as FastAPI
    participant R as Redis

    O1->>API: POST /approve (app-123)
    API->>R: SET application_lock:app-123 NX EX 30
    R-->>API: OK (lock acquired)
    O2->>API: POST /approve (app-123)
    API->>R: SET application_lock:app-123 NX EX 30
    R-->>API: nil (lock held)
    API-->>O2: 409 Conflict
    API-->>O1: 200 OK
    API->>R: DEL application_lock:app-123
```

---

## Decision Versioning

Every scoring run creates an immutable `DecisionVersion`. Versions are numbered sequentially per application (1, 2, 3…). No version is ever deleted. Approvals and rejections change only the version's `status` field. The application's `active_version_id` points to the currently active version.

```mermaid
graph LR
    v1[Version 1<br/>PENDING] -->|control mode| v2[Version 2<br/>PENDING]
    v2 -->|approved| v2a[Version 2<br/>APPROVED]
    v2 -->|control mode| v3[Version 3<br/>PENDING]
    style v2a fill:#22c55e,color:#fff
```

---

## Key Design Decisions

| Decision | Rationale |
|---|---|
| LangGraph `StateGraph` | Stateful multi-node pipelines with conditional edges for HITL interrupts |
| Pure-function Risk Engine | Deterministic, testable, no I/O side-effects |
| Redis `SET NX EX` | Lightweight advisory locks without DB overhead |
| Alembic async migrations | Safe schema evolution without downtime |
| Pydantic v2 everywhere | Runtime validation at every boundary |
| Gemini only in agentic nodes | LLM cost/latency contained; never in sync request path |
| Background tasks for initial analysis | Non-blocking HTTP response; long OCR/LLM work async |
| Version immutability | Full audit trail; enables reproducibility and regulatory compliance |
