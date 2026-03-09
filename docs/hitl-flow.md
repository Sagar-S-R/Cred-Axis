# CredAxis — HITL Flow

## What Is HITL?

**Human-In-The-Loop (HITL)** is the mechanism by which CredAxis pauses agentic processing and routes control to a human analyst when:

1. **OCR confidence is too low** — the extraction node could not reliably read the documents
2. **Feature validation fails** — required financial features are missing or logically impossible after extraction

Rather than silently producing an unreliable score, CredAxis surfaces the problem, captures the reason, and waits for an analyst to provide corrected data before resuming.

---

## HITL Trigger Points

```mermaid
graph TD
    EX[extraction node] -->|confidence < threshold| HITLa["requires_human = True\nhuman_reason = OCR confidence 0.62 < 0.75"]
    EX -->|confidence OK| VAL[validation]
    VAL --> RES[research]
    RES --> QUA[qualitative]
    QUA --> FE[feature_engineering]
    FE -->|validate_features raises| HITLb["requires_human = True\nhuman_reason = Missing feature: dscr"]
    FE -->|all features valid| RSK[risk_engine]
    HITLa --> EDGE{_should_interrupt}
    HITLb --> EDGE
    EDGE -->|requires_human = True| END["END (AWAITING_HITL)"]
    EDGE -->|requires_human = False| RSK
```

### Trigger 1: Low OCR Confidence

**Where:** `extraction` node, after Tesseract + Gemini extraction.

**Condition:** `result["confidence"] < settings.OCR_CONFIDENCE_THRESHOLD` (default 0.75)

**State changes:**
```python
state.requires_human = True
state.human_reason = f"OCR confidence {confidence:.2f} is below threshold {threshold:.2f}. Manual data entry required."
```

**Typical cause:** Blurry scan, unusual font, handwritten annotations, or low-DPI scan.

---

### Trigger 2: Feature Validation Failure

**Where:** `feature_engineering` node, after calling `validate_features(features)`.

**Condition:** `validate_features()` raises `ValueError`.

**State changes:**
```python
state.requires_human = True
state.human_reason = f"Feature validation failed: {str(e)}"
```

**Typical cause:** A key financial ratio could not be computed from the extracted text (e.g., DSCR was not present in the uploaded documents).

---

## Application Status on HITL

When HITL is triggered:
```
Application.status → AWAITING_HITL
Application.progress_stage → last completed stage
```

The frontend displays:
- `"Application requires human review"`
- `human_reason` string (what specifically failed)
- Form for analyst to enter corrected feature values

---

## HITL Resume Flow

```mermaid
sequenceDiagram
    participant O as Analyst
    participant API as FastAPI
    participant SVC as hitl_service
    participant EX as AgentExecutor
    participant RG as Resume Graph
    participant DB as PostgreSQL

    O->>API: POST /applications/{id}/hitl/resume\n{corrections: {dscr: 1.3, debt_equity_ratio: 1.8}}
    API->>SVC: service_resume_hitl(app_id, payload, db)
    SVC->>DB: Load application, verify AWAITING_HITL
    SVC->>API: 400 if not AWAITING_HITL
    SVC->>SVC: Acquire application_lock
    API-->>O: 409 if lock held
    SVC->>EX: agent_executor.resume(app_id, corrections)
    EX->>RG: graph.invoke(state + corrections)
    RG->>RG: resume_node → feature_engineering\n→ risk_engine → cam_generation
    RG-->>EX: AgentExecutionResult
    EX->>SVC: result
    SVC->>DB: Create DecisionVersion (v+1)\nparent_version = previous vN
    SVC->>DB: Update active_version_id
    SVC->>DB: Update status → SCORED
    SVC->>SVC: Release lock
    SVC-->>API: New version summary
    API-->>O: 200 {new_version_number: N+1, status: SCORED, grade: BBB}
```

---

## Resume Graph Details

The resume graph runs **4 nodes** — not the full 8-node initial pipeline:

| Node | Purpose |
|---|---|
| `resume_node` | Injects analyst corrections into `structured_features`, clears `requires_human` |
| `feature_engineering` | Re-validates and re-merges (now with corrected values) |
| `risk_engine_node` | Recomputes score with corrected features |
| `cam_generation` | Regenerates CAM with updated score |

Nodes that have already completed (`document_detection`, `extraction`, `validation`, `research`, `qualitative`) are **not re-run** — their results are preserved in state via LangGraph checkpointing.

---

## Correction Payload Schema

```json
{
  "corrections": {
    "debt_equity_ratio": 1.8,
    "interest_coverage_ratio": 2.1,
    "dscr": 1.3,
    "current_ratio": 1.4
  },
  "analyst_note": "Verified FY23 audited financials. Promoter has pledged personal residential property.",
  "analyst_id": "analyst-007"
}
```

**Rules:**
- Only keys present in `ALLOWED_FEATURES` are accepted
- All provided values must pass `validate_features()` after merge
- `analyst_note` is stored in `DecisionVersion.modification_summary`
- If no correction resolves the validation failure, returns 400

---

## HITL Guard in Service

```python
async def service_resume_hitl(application_id, payload, db):
    app = await crud.get_application_or_404(db, application_id)
    
    if app.status != ApplicationStatus.AWAITING_HITL:
        raise HTTPException(
            status_code=400,
            detail=f"Application is not awaiting HITL. Current status: {app.status}"
        )
    
    async with application_lock(application_id):
        result = await agent_executor.resume(application_id, payload.corrections)
        # ... create version, update status
```

This prevents resume attempts on applications that are `PROCESSING`, `SCORED`, etc.

---

## Audit Trail for HITL

Every HITL event is fully recorded:

1. **`AgentStepLog`** — `extraction` or `feature_engineering` node with `status="HITL_TRIGGERED"` and `error_message=human_reason`
2. **`AgentStepLog`** — `resume_node` with `input_summary={analyst_id, corrections}` on resume
3. **`DecisionVersion.modification_summary`** — the correction payload and analyst note
4. **`DecisionVersion.parent_version`** — links new version to pre-HITL version
5. **Audit log JSON event** — `application.hitl_resumed` action emitted
