# CredAxis — Backend Design

## Module Layout

```
backend/
├── __init__.py
├── main.py                  # FastAPI app factory
├── core/
│   ├── config.py            # Settings (env-driven)
│   ├── database.py          # Async SQLAlchemy engine + session
│   └── redis_client.py      # Redis pool + application_lock()
├── models/                  # SQLAlchemy ORM models
│   ├── application.py
│   ├── decision_version.py
│   ├── agent_step_log.py
│   ├── risk_feature.py
│   └── chat_message.py
├── schemas/                 # Pydantic v2 request/response schemas
│   ├── application.py
│   ├── decision_version.py
│   ├── agent_step_log.py
│   └── chat_message.py
├── crud/                    # Single-table DB operations
│   ├── application_crud.py
│   ├── version_crud.py
│   ├── agent_step_crud.py
│   ├── chat_crud.py
│   └── risk_feature_crud.py
├── services/                # Business logic + orchestration
│   ├── application_service.py
│   ├── version_service.py
│   ├── hitl_service.py
│   └── chat_service.py
├── api/
│   ├── router.py            # Aggregated APIRouter
│   └── endpoints/
│       ├── applications.py  # All /applications routes
│       └── health.py        # /health + /
├── agentic/                 # LangGraph orchestration
├── risk_engine/             # Pure-math scoring
├── storage/                 # File I/O abstraction
├── utils/
│   ├── logger.py            # Structured stdout logger
│   └── audit_logger.py      # JSON audit event emitter
├── scripts/
│   └── load_mock_application.py
├── tests/
│   ├── test_api.py
│   ├── test_locking.py
│   └── test_versioning.py
└── alembic/                 # DB migration engine
```

---

## Core Modules

### `core/config.py` — Settings

Single `Settings` class using `pydantic-settings`. All values read from environment variables or `.env` file. Exposes a module-level `settings` singleton accessed by all other modules.

Key settings:
| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://...` | Async PostgreSQL DSN |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis DSN |
| `GEMINI_API_KEY` | — | Required for LLM calls |
| `BASE_INTEREST_RATE` | `0.10` | Base lending rate (10%) |
| `RISK_PREMIUM_MULTIPLIER` | `0.05` | Score-to-rate conversion |
| `OCR_CONFIDENCE_THRESHOLD` | `0.75` | Below this → HITL |
| `LOCK_TIMEOUT_SECONDS` | `30` | Redis lock TTL |
| `MAX_RETRY_LLM` | `2` | Gemini retry count |

### `core/database.py` — Async SQLAlchemy

```python
engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
AsyncSessionFactory = async_sessionmaker(engine, expire_on_commit=False)
Base = DeclarativeBase()

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```

The `get_db` dependency is used in all route handlers via FastAPI's dependency injection.

### `core/redis_client.py` — Distributed Locking

```python
@asynccontextmanager
async def application_lock(application_id: str):
    key = f"application_lock:{application_id}"
    acquired = await redis.set(key, "1", nx=True, ex=settings.LOCK_TIMEOUT_SECONDS)
    if not acquired:
        raise HTTPException(status_code=409, detail="Application is being modified")
    try:
        yield
    finally:
        await redis.delete(key)
```

**Important properties:**
- `NX` (set-if-not-exists) makes the operation atomic at the Redis level
- `EX` (expiry) prevents deadlock if the process crashes while holding the lock
- Raising `HTTPException(409)` inside the context manager propagates cleanly through FastAPI

---

## Service Layer

Services contain all business rules. They are the only layer that:
- Acquires Redis locks before mutations
- Calls `AgentExecutor`
- Orchestrates multi-CRUD-call transactions

### `services/application_service.py`

**`service_start_analysis()`** — the most complex service:

1. Load application, check status is `INITIALIZED` or `FAILED` (else 409)
2. Set status to `PROCESSING` *immediately* (before async work) — idempotency guard
3. `background_tasks.add_task(_run_initial_analysis, application_id)`
4. Return `202 Accepted`

**`_run_initial_analysis()`** (background):
- Creates its own DB session (background tasks outlive the request context)
- Calls `agent_executor.run_initial(application_id)`
- On success: creates `DecisionVersion`, sets `active_version`, status → `SCORED` or `AWAITING_HITL`
- On any exception: status → `FAILED`, logs error step

### `services/version_service.py`

**`service_approve_version()`**:
```
async with application_lock(app_id):
    await crud.approve_version(db, version_id)
    await crud.set_active_version(db, app_id, version_id)
    await crud.update_application_status(db, app_id, APPROVED)
```

**`service_run_control_mode()`**:
```
async with application_lock(app_id):
    result = await agent_executor.run_control(app_id, modification_object)
    new_version = await crud.create_version(db, ..., parent_version=current_version_number)
    await crud.set_active_version(db, app_id, new_version.id)
```

---

## API Layer

Routes are thin: deserialize → call service → serialize. No business logic in routes.

```python
@router.post("/{application_id}/start", status_code=202)
async def start_analysis(
    application_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> ApplicationResponse:
    return await service_start_analysis(application_id, background_tasks, db)
```

---

## Idempotency Strategy

| Operation | Idempotency Guard |
|---|---|
| `POST /applications` | Duplicate document hashes rejected via unique constraint |
| `POST /start` | Check status not in `{PROCESSING, SCORED, ...}` → 409 |
| `POST /approve` | Redis lock prevents concurrent approval |
| `POST /chat` | Each chat message creates new version; natural monotonic |

---

## Audit Logging

Every state-changing operation emits a structured JSON audit event:

```python
audit_log(
    action="application.approved",
    application_id=app_id,
    version_number=version.version_number,
    context={"officer_id": officer_id, "score": score},
)
```

Emitted to the `credaxis.audit` Python logger. Can be forwarded to any log aggregator (Elasticsearch, CloudWatch) by reconfiguring the handler.

---

## Error Handling

Global exception handler in `main.py`:

```python
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.exception("Unhandled exception")
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
```

`HTTPException` propagates naturally. Background task failures are caught internally and recorded as `FAILED` application status + `AgentStepLog` error entry.
